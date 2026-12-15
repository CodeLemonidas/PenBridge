"""Opt-in primary monitor capture. Frames stay in memory."""
from io import BytesIO
from PIL import Image, ImageDraw, ImageGrab


class ScreenPreview:
    def __init__(self, sink, dry_run=False, max_width=1280):
        self.size = (sink.width, sink.height)
        factor = min(1, max_width / max(self.size))
        self.output_size = tuple(max(1, round(d * factor)) for d in self.size)
        self.dry_run = dry_run
        self.counter = 0

    def frame(self):
        if self.dry_run:
            img = Image.new('RGB', self.output_size, '#332742')
            self.counter += 1
            ImageDraw.Draw(img).text((40, 40), f'Pencil Bridge | TEST {self.counter}', fill='white')
        else:
            img = ImageGrab.grab(all_screens=False)
            if img.size != self.size:
                raise RuntimeError('Rozdzielczosc monitora zmienila sie. Uruchom program ponownie.')
            if img.size != self.output_size:
                img = img.resize(self.output_size, Image.Resampling.BILINEAR)
        out = BytesIO()
        img.save(out, 'JPEG', quality=76, subsampling=0)
        return out.getvalue()
