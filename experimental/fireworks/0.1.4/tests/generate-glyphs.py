#!/usr/bin/env python3
"""Regenerate embedded 16x16 glyphs and SHOW_TEXT using an installed CJK font."""
import argparse,re
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
DEFAULT="新年快乐你好世界和平联合国烟花秀！。，？、；：!.,?;:0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PUNCT=set("！。，？、；：!.,?;:")
def quote(s):
    return '"'+s.replace('\\','\\\\').replace('"','\\"').replace('\n','\\n').replace('\r','\\r').replace('\t','\\t')+'"'
def glyph(font,ch):
    img=Image.new("L",(16,16))
    ImageDraw.Draw(img).text((8,13),ch,font=font,fill=255,anchor="ms")
    binary=img.point(lambda x:255 if x>=100 else 0)
    box=binary.getbbox()
    if not box:return ["0"*16]*16
    l,r=(box[0],box[2]) if ch in PUNCT else (0,16)
    return [''.join('1' if binary.getpixel((x,y)) else '0' for x in range(l,r)) for y in range(16)]
p=argparse.ArgumentParser();p.add_argument("script",type=Path);p.add_argument("--text",default="新年快乐！");p.add_argument("--font",default="/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc");p.add_argument("--index",type=int,default=2);a=p.parse_args()
font=ImageFont.truetype(a.font,15,index=a.index)
chars=list(dict.fromkeys(DEFAULT+''.join(c for c in a.text if not c.isspace())))
rows=["-- BEGIN GENERATED GLYPHS","local Glyphs = {"]
for c in chars:rows.append('\t['+quote(c)+'] = { '+', '.join(quote(row) for row in glyph(font,c))+' },')
rows.extend(["}","-- END GENERATED GLYPHS"])
old=a.script.read_text()
new,n=re.subn(r'-- BEGIN GENERATED GLYPHS.*?-- END GENERATED GLYPHS',lambda _: '\n'.join(rows),old,flags=re.S)
assert n==1
new,n=re.subn(r'(?m)^local SHOW_TEXT = .*$',lambda _: 'local SHOW_TEXT = '+quote(a.text),new)
assert n==1
a.script.write_text(new)
print("Generated",len(chars),"glyphs",font.getname())
