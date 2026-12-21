"""Set the QuickTime sample-entry vendor of a ProRes 4444 MOV to 'appl' and
check the depth field is 32 (the flag NLEs read to detect the alpha channel)."""
import sys
path = sys.argv[1]
with open(path, 'r+b') as fh:
    d = fh.read()
    s = d.find(b'ap4h') - 4
    assert s >= 0 and d[s + 4:s + 8] == b'ap4h', 'no ProRes 4444 sample entry'
    fh.seek(s + 20)
    fh.write(b'appl')
    depth = int.from_bytes(d[s + 82:s + 84], 'big')
print(f'{path}: vendor=appl depth={depth}')
assert depth == 32, 'alpha channel not flagged'
