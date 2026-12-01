"""Master timing for the KupiMotor spot. All times in seconds of the final timeline.
VO (ElevenLabs engine via Higgsfield, voice 'Marcus') is placed at VO_OFFSET."""
VO_OFFSET = 0.40
FPS = 60
W, H = 1080, 1920
DURATION = 34.2

def T(vo_t): return vo_t + VO_OFFSET

# word cues measured from the VO take (silence detection + Whisper word timestamps)
CUE = dict(
    ma=T(0.00), samo=T(0.22), gledam=T(0.50),
    tako=T(2.54), pocinje=T(3.54),
    pet=T(5.19), cenu=T(7.10), sledeceg=T(7.50), kilometara=T(9.50), kome=T(10.56), posaljes=T(11.60), oglas1=T(12.20),
    kada=T(13.83), prodas=T(14.78), svoj=T(15.18),
    samo2=T(16.83), izdiktiras=T(17.14), opis=T(17.78), ai=T(18.62), sastavis=T(19.52), oglas2=T(20.12),
    motori=T(21.79), kvadovi=T(22.48), oprema=T(23.24), servisi=T(23.70), sve=T(24.68), mestu=T(25.34),
    kupimotor=T(27.00), preuzmi=T(27.98), aplikaciju=T(28.36),
    znamo=T(30.36), gledas=T(31.54), vo_end=T(32.20),
)
S1, S2, S3, S4, S5 = 0.0, T(5.05), T(13.70), T(21.55), T(26.55)

# subtitle lines (shown at top safe area); hero words take over where marked
SUBS = [
    (T(2.54), T(4.19), "Tako uvek počinje."),
    (T(5.19), T(8.60), "Pet minuta kasnije već znaš cenu sledećeg motora,"),
    (T(8.94), T(12.67), "koliko ima kilometara i kome ćeš prvo da pošalješ oglas."),
    (T(13.83), T(15.64), "A kad odlučiš da prodaš svoj?"),
    (T(16.83), T(18.40), "Samo izdiktiraš opis,"),
    (T(18.52), T(20.61), "a AI ti pomogne da sastaviš oglas."),
]
KEYWORDS = {'cenu', 'kilometara', 'pošalješ', 'prodaš', 'izdiktiraš', 'AI', 'oglas', 'aplikaciju'}
