import sys, os
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
FAM="Lockin Grotesk"; PS="LockinGrotesk"; K=float(sys.argv[1]) if len(sys.argv)>1 else 0.45
OUT="out"; os.makedirs(OUT,exist_ok=True)
weights=[("Light",300),("Regular",400),("Medium",500),("SemiBold",600),("Bold",700),("Black",900)]
srcs={False:"src/Archivo%5Bwdth%2Cwght%5D.ttf",True:"src/Archivo-Italic%5Bwdth%2Cwght%5D.ttf"}
def inst(path,w,wd): return instantiateVariableFont(TTFont(path),{"wght":w,"wdth":wd},updateFontNames=False)
def extrap(a,b): return round(b+K*(b-a))
for ital,path in srcs.items():
  for wn,w in weights:
    lo=inst(path,w,100); f=inst(path,w,125)
    gl,gh=lo["glyf"],f["glyf"]
    for g in f.getGlyphOrder():
      A,B=gl[g],gh[g]
      if B.isComposite():
        for ca,cb in zip(A.components,B.components):
          cb.x=extrap(ca.x,cb.x); cb.y=extrap(ca.y,cb.y)
      elif B.numberOfContours>0:
        ca,cb=A.getCoordinates(gl)[0],B.coordinates
        for i,((xa,ya),(xb,yb)) in enumerate(zip(ca,cb)):
          cb[i]=(extrap(xa,xb),extrap(ya,yb))
      wa,_=lo["hmtx"][g]; wb,lb=f["hmtx"][g]; f["hmtx"][g]=(max(0,extrap(wa,wb)),lb)
    T=26
    for g in f.getGlyphOrder():
      B=gh[g]; adv=f["hmtx"][g][0]
      if adv>0 and g not in ("space","nbspace","uni00A0"):
        if B.isComposite():
          pass
        elif B.numberOfContours>0:
          B.coordinates.translate((-T//2,0))
        f["hmtx"][g]=(adv-T,0)
    for g in f.getGlyphOrder():
      B=gh[g]
      if B.numberOfContours!=0: B.recalcBounds(gh)
      f["hmtx"][g]=(f["hmtx"][g][0], getattr(B,"xMin",0))
    # scale GPOS kerning/positioning by width ratio is skipped; extrapolate via value records
    for t in ("STAT","fvar","gvar","avar","HVAR","MVAR","cvar","DSIG"):
      if t in f: del f[t]
    style=(wn+" Italic") if ital else wn
    if style=="Regular Italic": style="Italic"
    rib = style if style in ("Regular","Italic","Bold","Bold Italic") else ("Italic" if ital else "Regular")
    fam1 = FAM if style in ("Regular","Italic","Bold","Bold Italic") else f"{FAM} {wn}"
    n=f["name"]; n.names=[r for r in n.names if r.nameID in (0,7,8,9,11,12,13,14)]
    ps=f"{PS}-{style.replace(' ','')}"
    for nid,val in {1:fam1,2:rib,3:f"1.000;{ps}",4:f"{FAM} {style}",5:"Version 1.000",6:ps,16:FAM,17:style}.items():
      n.setName(val,nid,3,1,0x409)
    n.setName(f"Copyright 2020 The Archivo Project Authors (https://github.com/Omnibus-Type/Archivo). Modified 2026 as {FAM}.",0,3,1,0x409)
    os2=f["OS/2"]; os2.usWeightClass=w; os2.usWidthClass=5
    sel=0; 
    if ital: sel|=1
    if wn=="Bold": sel|=32
    if not ital and wn!="Bold": sel|=64
    os2.fsSelection=(os2.fsSelection & ~(1|32|64)) | sel | 128
    f["head"].macStyle=(1 if wn=="Bold" else 0)|(2 if ital else 0)
    f["post"].italicAngle = f["post"].italicAngle if ital else 0
    f.save(f"{OUT}/{ps}.ttf"); print(ps)
