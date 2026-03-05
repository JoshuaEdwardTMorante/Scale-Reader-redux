import io
from openpyxl.drawing.image import Image

print('Image class:', Image)
print('Attributes:', dir(Image))

# create dummy Image to inspect attributes and _data behavior
img = Image(io.BytesIO(b"test"))
print('img.__dict__:', img.__dict__)
try:
    data = img._data()
    print('img._data() returned', type(data), len(data))
except Exception as e:
    print('img._data() error:', e)
print('img.path', getattr(img, 'path', None))
print('img.anchor', getattr(img, 'anchor', None))
