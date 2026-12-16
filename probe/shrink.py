import glob
from PIL import Image
for f in glob.glob('probe/out/*.html'):
    b = open(f, 'rb').read(4)
    if b == b'\x89PNG' or b[:3] == b'\xff\xd8\xff':
        im = Image.open(f).convert('RGBA')
        bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        bg.convert('L').quantize(8).save(f, 'PNG', optimize=True)
