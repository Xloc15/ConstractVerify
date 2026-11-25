from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

target = Path(__file__).with_name('sample_contract.png')
font = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 30)
image = Image.new('RGB', (1000, 1300), 'white')
draw = ImageDraw.Draw(image)
lines = [
    'HỢP ĐỒNG DEMO - DỮ LIỆU GIẢ LẬP',
    'Số tiền trên hợp đồng: 10.000.000 đồng',
    'Bên vay thực nhận 8.000.000 đồng.',
    'Bên vay thanh toán phí hồ sơ 2.000.000 đồng khi nhận tiền.',
    'Ngày nhận: 25/11/2026.',
    'Ngày trả: 25/02/2027; số tiền trả: 10.300.000 đồng.',
]
for index, line in enumerate(lines):
    draw.text((35, 50 + index * 70), line, font=font, fill='black')
image.save(target)
