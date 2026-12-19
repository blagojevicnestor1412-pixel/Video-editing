"""Word-level forced alignment for Serbian (Latin) speech with torchaudio MMS_FA.

The MMS aligner only knows a-z and the apostrophe, so words are romanized for the
acoustic model (č/ć -> c, š -> s, ž -> z, đ -> dj, numbers spelled out); the caption keeps the
original spelling.  Also scores alternative transcriptions of a passage against the audio
(log-likelihood of the best CTC path), which settles words a transcriber is unsure about.

library use:
    al = Aligner("audio16k.f32")
    al.score("takmicicu se u", 6.1, 7.0)            -> float (higher = better fit)
    al.align(["Takmičiću", "se", ...], 6.1, 9.3)     -> [(word, start, end, score), ...]
"""
import re
import unicodedata

import numpy as np
import torch
import torchaudio
import torchaudio.functional as F

SR = 16000
SPELL = {  # spoken forms of the numbers that occur in the captions
    "20.": "dvadesetog", "500": "petsto", "91": "devedeset jedan", "77": "sedamdeset sedam",
}


def romanize(word):
    w = SPELL.get(word.rstrip("*"), word.rstrip("*")).lower()
    w = w.replace("đ", "dj")
    w = unicodedata.normalize("NFKD", w)
    w = "".join(ch for ch in w if not unicodedata.combining(ch))
    return re.sub(r"[^a-z' ]", "", w.replace("-", " ")).split()


class Aligner:
    def __init__(self, f32_path):
        self.audio = torch.from_numpy(np.fromfile(f32_path, np.float32).copy())
        bundle = torchaudio.pipelines.MMS_FA
        self.model = bundle.get_model(with_star=False).eval()
        self.dic = bundle.get_dict(star=None)
        self.ratio = None

    def emission(self, t0, t1):
        a = self.audio[int(t0 * SR):int(t1 * SR)][None]
        with torch.inference_mode():
            em, _ = self.model(a)
        em = torch.log_softmax(em, -1)
        self.ratio = a.shape[1] / em.shape[1] / SR          # seconds per emission frame
        return em

    def _tokens(self, pieces):
        return [self.dic[c] for p in pieces for c in p]

    def score(self, text, t0, t1):
        em = self.emission(t0, t1)
        pieces = [p for w in text.split() for p in romanize(w)]
        tgt = torch.tensor([self._tokens(pieces)], dtype=torch.int32)
        _, scores = F.forced_align(em, tgt, blank=0)
        return float(scores.sum())

    def align(self, words, t0, t1):
        """Returns [(word, start_s, end_s, mean_token_prob)] in absolute seconds."""
        em = self.emission(t0, t1)
        parts = [romanize(w) for w in words]
        flat = [p for ps in parts for p in ps]
        tgt = torch.tensor([self._tokens(flat)], dtype=torch.int32)
        ali, scores = F.forced_align(em, tgt, blank=0)
        spans = F.merge_tokens(ali[0], scores[0].exp())
        out, k = [], 0
        for w, ps in zip(words, parts):
            n = sum(len(p) for p in ps)
            sp = spans[k:k + n]
            k += n
            out.append((w, t0 + sp[0].start * self.ratio, t0 + sp[-1].end * self.ratio,
                        float(np.mean([s.score for s in sp]))))
        return out
