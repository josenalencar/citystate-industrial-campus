import bpy,sys,numpy as np,os
a=sys.argv[sys.argv.index('--')+1:]; out=a[0]; files=a[1:]; cols=5; t=360
tiles=[]
for f in files:
    im=bpy.data.images.load(f); im.scale(t,t); p=np.array(im.pixels[:],np.float32).reshape(t,t,4); bg=np.array([0.2,0.2,0.22,1],np.float32); al=p[:,:,3:4]; tiles.append(p*al+bg*(1-al))
rows=(len(tiles)+cols-1)//cols; S=np.zeros((rows*t,cols*t,4),np.float32); S[:,:,3]=1
for i,p in enumerate(tiles): r=rows-1-i//cols; c=i%cols; S[r*t:(r+1)*t,c*t:(c+1)*t]=p
o=bpy.data.images.new('s',cols*t,rows*t); o.pixels=S.ravel(); o.filepath_raw=out; o.file_format='PNG'; o.save()
