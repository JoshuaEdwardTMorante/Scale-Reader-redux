import io
from openpyxl import Workbook, load_workbook
from openpyxl.drawing.image import Image

# Create workbook with an embedded image
wb = Workbook()
ws = wb.active
# use an actual image file from project
img_path = 'media/products/skipJack.jfif'
img = Image(img_path)
img.anchor = 'A1'
ws.add_image(img)

# save to temporary file
tmpfile = 'scripts/test_with_image.xlsx'
wb.save(tmpfile)
print('Saved workbook with image to', tmpfile)

# now reload workbook and inspect images
wb2 = load_workbook(tmpfile)
ws2 = wb2.active
print('Loaded workbook, sheet', ws2.title)
print('Worksheet images:', ws2._images)
for im in ws2._images:
    print('Image object', im)
    # anchor maybe has attributes
    print(' anchor type', type(im.anchor), 'anchor', im.anchor)
    if hasattr(im.anchor, '_from'):
        print(' anchor from row,col', im.anchor._from.row, im.anchor._from.col)
    try:
        data = im._data()
        print(' image data length', len(data))
    except Exception as e:
        print('error getting data', e)
    print(' path', getattr(im, 'path', None))
    print(' _path', getattr(im, '_path', None))
    print(' _id', getattr(im, '_id', None))
    # try to save to file
    if data:
        with open('scripts/extracted_image.png', 'wb') as f:
            f.write(data)
        print('wrote extracted_image.png')

