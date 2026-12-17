import sys
from PIL import Image
import os; os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('shots', exist_ok=True)  # outputs stay in tools/sitecheck/
out, cols, scale, files = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), sys.argv[4:]
ims = [Image.open(f).convert('RGB') for f in files]
w, h = int(ims[0].width * scale), int(ims[0].height * scale)
rows = (len(ims) + cols - 1) // cols
S = Image.new('RGB', (cols * w + (cols - 1) * 8, rows * h + (rows - 1) * 8), (255, 0, 255))
for i, im in enumerate(ims):
    S.paste(im.resize((w, int(im.height * scale))), ((i % cols) * (w + 8), (i // cols) * (h + 8)))
S.save(out)
