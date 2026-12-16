import glob
from PIL import Image
for f in glob.glob('probe/out/*.html'):
    b = open(f, 'rb').read(4)
    if b == b'\x89PNG' or b[:3] == b'\xff\xd8\xff':
        Image.open(f).convert('L').quantize(8).save(f, 'PNG', optimize=True)
