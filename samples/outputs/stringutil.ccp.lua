-- This file was protcted by caca poopoo v3
return(function(...)
local function Xb6ZzcjZVsZ8YO2aLSI6ZSe8qV5Ru4wxS67kXZnuyYUriAFkls4XXMUNfFO(x) x=bit32.bxor(x,bit32.lshift(x,13)) x=bit32.bxor(x,bit32.rshift(x,17)) x=bit32.bxor(x,bit32.lshift(x,5)) return x end
local function AjukkZOqDGkCq5tjJmMNOZCIDkT4xvz9cA6EvJKSo23ZD624yTA8k(s,ci) local st=bit32.bxor(4236021471,ci) st=Xb6ZzcjZVsZ8YO2aLSI6ZSe8qV5Ru4wxS67kXZnuyYUriAFkls4XXMUNfFO(Xb6ZzcjZVsZ8YO2aLSI6ZSe8qV5Ru4wxS67kXZnuyYUriAFkls4XXMUNfFO(st)) local t={} local bb=string.byte local ch=string.char for j=1,#s do st=Xb6ZzcjZVsZ8YO2aLSI6ZSe8qV5Ru4wxS67kXZnuyYUriAFkls4XXMUNfFO(st) t[j]=ch(bit32.bxor(bb(s,j),bit32.band(st,255))) end return table.concat(t) end

local function dwiWHhKbSj5CUSLbTrGMN5gZWS6kO8LUqPUEe2Yqa8ixRNKdY7D84TvPqS(kHfJ2aLaTAymlhCz2rWPv1PCFBt0BKMm1SpIdyG7ed6UHxqPBgr6NBxpN6Tmn2HPFAmYoZKr4h,CFC77BdZbSDBYClsfb5mw8Xy4PkGe2sYulUhBtOpAA8wBVTI2gVhfgbmtL3N)
local unpk=table.unpack or unpack
local function KhI7YnoCFG12XL0zUAQezzKMi0MXZMVcNMkUrMwS6gJPyK7rc8C5(...) return {n=select('#',...),...} end
local function mzoaL1p27hBWHiFimrOE7HFXB9i1I9uUrcrFW53aNYJcjsUkV9I5NEceQoU3A(pr,i)
local cc=pr.d7bvHzSO3Q15gLROPERpDdLIt6074Cx9PIQEWAYqCqU if not cc then cc={} pr.d7bvHzSO3Q15gLROPERpDdLIt6074Cx9PIQEWAYqCqU=cc end
local v=cc[i] if v==nil then
v=pr.eWiW0UUz5dsN3BaIKrm997eCHYCeo1nbM88F4zZDe6Kd[i] if pr.EjCWb1fM2yeqRR74BFsqF245EHzYLQh5oWqua1YLt3fK0[i]==1 then v=AjukkZOqDGkCq5tjJmMNOZCIDkT4xvz9cA6EvJKSo23ZD624yTA8k(v,i) end cc[i]=v end
return v end
local v6pODaM19XS0HwCc7LGWpHhdzfe2aMc7tZgeEl0Z7AuO21T7n76w7zM3UbZfnU
local function yed8iSfz2LvENqSfW6BAotXZMhnghvsD26QV0DBkhtjdbZgDeQDNZ5D3nGCV(pr,U) return function(...) return v6pODaM19XS0HwCc7LGWpHhdzfe2aMc7tZgeEl0Z7AuO21T7n76w7zM3UbZfnU(pr,U,...) end end
v6pODaM19XS0HwCc7LGWpHhdzfe2aMc7tZgeEl0Z7AuO21T7n76w7zM3UbZfnU=function(pr,U,...)
local C=pr.bvjiM00hAgDQZbHkkU0pYNoMBPYwpOYBIZ7eEkWKb83NE local PR=pr.WQBQXAkTyeM8JcaVwpJh1fsfAXrtXkIbsf local np=pr.WBf7NbsAGPQVG2pI2Uf1xXxNNA93IanVhQkkYuEPAeVT1vkSPb
local R={} local VA
local na=select('#',...) local ar={...}
for i=1,np do R[i]=ar[i] end
if pr.K1BKUQ7Zq7Lk1EftHegYSpDKZ2njDNeVHM1VoOIJw5HgGE9q1ikYmgPJpR then local vn=na-np if vn<0 then vn=0 end VA={n=vn} for i=1,vn do VA[i]=ar[np+i] end end
local top=1 local pc=1
while true do
local ins=C[pc] pc=pc+1
local op=ins[1] local a=ins[2] local b=ins[3] local c=ins[4]
if op==8 then CFC77BdZbSDBYClsfb5mw8Xy4PkGe2sYulUhBtOpAA8wBVTI2gVhfgbmtL3N[mzoaL1p27hBWHiFimrOE7HFXB9i1I9uUrcrFW53aNYJcjsUkV9I5NEceQoU3A(pr,b)]=R[a]
elseif op==27 then R[a]={}
elseif op==13 then R[a]=R[b]%R[c]
elseif op==39 then R[a]=(R[b]==R[c])
elseif op==36 then pc=b
elseif op==40 then R[a].v=R[b]
elseif op==9 then R[a]=R[b]/R[c]
elseif op==15 then R[a]=R[b]*R[c]
elseif op==38 then local ob=R[b] R[a+1]=ob R[a]=ob[mzoaL1p27hBWHiFimrOE7HFXB9i1I9uUrcrFW53aNYJcjsUkV9I5NEceQoU3A(pr,c)]
elseif op==14 then R[a]=(R[b]<=R[c])
elseif op==5 then R[a]=not R[b]
elseif op==30 then if b==-1 then for i=1,VA.n do R[a+i-1]=VA[i] end top=a+VA.n else for i=1,b do R[a+i-1]=VA[i] end end
elseif op==34 then R[a]=-R[b]
elseif op==16 then if R[a] then pc=b end
elseif op==7 then R[a]=(R[b]~=R[c])
elseif op==31 then R[a]=CFC77BdZbSDBYClsfb5mw8Xy4PkGe2sYulUhBtOpAA8wBVTI2gVhfgbmtL3N[mzoaL1p27hBWHiFimrOE7HFXB9i1I9uUrcrFW53aNYJcjsUkV9I5NEceQoU3A(pr,b)]
elseif op==2 then R[a]=R[b]
elseif op==23 then R[a]=R[b]..R[c]
elseif op==25 then local nn=top-b local tt=R[a] for j=0,nn-1 do tt[c+j]=R[b+j] end
elseif op==21 then R[a]=U[b].v
elseif op==22 then R[a]=R[b]^R[c]
elseif op==29 then local cp=PR[b] local ds=cp.wJkFWdXwiTRZKMZVaILLXfQxkShz73XJZIRTeUkWZaDwjdH0 local ups={} for i=1,#ds do local d=ds[i] if d[1]==0 then ups[i]=R[d[2]] else ups[i]=U[d[2]] end end R[a]=yed8iSfz2LvENqSfW6BAotXZMhnghvsD26QV0DBkhtjdbZgDeQDNZ5D3nGCV(cp,ups)
elseif op==20 then R[a][R[b]]=R[c]
elseif op==3 then R[a]=R[b].v
elseif op==35 then R[a]=R[b][mzoaL1p27hBWHiFimrOE7HFXB9i1I9uUrcrFW53aNYJcjsUkV9I5NEceQoU3A(pr,c)]
elseif op==42 then R[a]=#R[b]
elseif op==11 then R[a]=R[b]-R[c]
elseif op==43 then if not R[a] then pc=b end
elseif op==18 then if R[a+2]==0 then error("'for' step is zero") end R[a]=R[a]-R[a+2] pc=b
elseif op==37 then local st=R[a+2] R[a]=R[a]+st local idx=R[a] local lim=R[a+1] local go if st>=0 then go=idx<=lim else go=idx>=lim end if go then R[a+3]=idx pc=b end
elseif op==26 then R[a][mzoaL1p27hBWHiFimrOE7HFXB9i1I9uUrcrFW53aNYJcjsUkV9I5NEceQoU3A(pr,b)]=R[c]
elseif op==10 then local nn if b==-1 then nn=top-a else nn=b end if nn==0 then return end local t={} for i=1,nn do t[i]=R[a+i-1] end return unpk(t,1,nn)
elseif op==6 then R[a]=R[b]//R[c]
elseif op==4 then R[a]=R[b]+R[c]
elseif op==41 then U[b].v=R[a]
elseif op==19 then local cv=R[b] local cl={} cl.v=cv R[a]=cl
elseif op==12 then R[a]=mzoaL1p27hBWHiFimrOE7HFXB9i1I9uUrcrFW53aNYJcjsUkV9I5NEceQoU3A(pr,b)
elseif op==33 then R[a]=(b==1)
elseif op==17 then local f=R[a] local nn if b==-1 then nn=top-a-1 else nn=b end local rs=KhI7YnoCFG12XL0zUAQezzKMi0MXZMVcNMkUrMwS6gJPyK7rc8C5(f(unpk(R,a+1,a+nn))) if c==-1 then local rn=rs.n for i=1,rn do R[a+i-1]=rs[i] end top=a+rn else for i=1,c do R[a+i-1]=rs[i] end end
elseif op==28 then R[a]=R[b][R[c]]
elseif op==1 then local f=R[a] local rs=KhI7YnoCFG12XL0zUAQezzKMi0MXZMVcNMkUrMwS6gJPyK7rc8C5(f(R[a+1],R[a+2])) local f1=rs[1] if f1~=nil then R[a+2]=f1 for i=1,b do R[a+3+i-1]=rs[i] end pc=c end
elseif op==32 then R[a]=(R[b]<R[c])
elseif op==24 then for i=a,a+b do R[i]=nil end
end
end
end
return v6pODaM19XS0HwCc7LGWpHhdzfe2aMc7tZgeEl0Z7AuO21T7n76w7zM3UbZfnU(kHfJ2aLaTAymlhCz2rWPv1PCFBt0BKMm1SpIdyG7ed6UHxqPBgr6NBxpN6Tmn2HPFAmYoZKr4h,U or {},...)
end
local function J9PhNFw0kPZfYTe9tasLB03hsCtjLo0Wza6CNerJuhb(B)
local pos=1 local byte=string.byte local sub=string.sub
local function u() local r=0 local p=1 while true do local c=byte(B,pos) pos=pos+1 if c<128 then r=r+c*p break else r=r+(c-128)*p p=p*128 end end return r end
local function dp()
local pr={}
pr.WBf7NbsAGPQVG2pI2Uf1xXxNNA93IanVhQkkYuEPAeVT1vkSPb=u()
pr.K1BKUQ7Zq7Lk1EftHegYSpDKZ2njDNeVHM1VoOIJw5HgGE9q1ikYmgPJpR=(byte(B,pos)~=0) pos=pos+1
local nc=u() local cd={} for i=1,nc do cd[i]={u(),u()-1,u()-1,u()-1} end pr.bvjiM00hAgDQZbHkkU0pYNoMBPYwpOYBIZ7eEkWKb83NE=cd
local nk=u() local K={} local KE={} for i=1,nk do local tg=byte(B,pos) pos=pos+1 local ln=u() local s=sub(B,pos,pos+ln-1) pos=pos+ln if tg==2 then K[i]=s KE[i]=1 else K[i]=tonumber(s) KE[i]=0 end end pr.eWiW0UUz5dsN3BaIKrm997eCHYCeo1nbM88F4zZDe6Kd=K pr.EjCWb1fM2yeqRR74BFsqF245EHzYLQh5oWqua1YLt3fK0=KE
local npr=u() local PR={} for i=1,npr do PR[i]=dp() end pr.WQBQXAkTyeM8JcaVwpJh1fsfAXrtXkIbsf=PR
local nu=u() local U={} for i=1,nu do local kd=byte(B,pos) pos=pos+1 U[i]={kd,u()} end pr.wJkFWdXwiTRZKMZVaILLXfQxkShz73XJZIRTeUkWZaDwjdH0=U
return pr end
return dp() end
local BFEk5cIkGFAdyCe20BjMMfo1TgMbt2P5z0H1hWIMkDa="\x00\x01L\x1d\x02\x02\x01\x1d\x03\x03\x01\x1d\x04\x04\x01\x1d\x05\x05\x01\x1d\x06\x06\x01\x0c\x07\x02\x01\x02\x08\x02\x01\x02\n\x03\x01\x02\x0b\x07\x01\x11\n\x02\x02\x02\x09\n\x01\x0c\n\x03\x01\x11\x08\x03\x02\x0c\x09\x04\x01\x02\x0b\x08\x01*\n\x0b\x01\x0c\x0b\x04\x01\x12\x09\x1c\x01\x02\x0d\x08\x01\x02\x0e\x0c\x01\x02\x0f\x03\x01\x02\x11\x08\x01\x02\x12\x0c\x01\x1c\x10\x11\x12\x11\x0f\x02\x02\x14\x0d\x0e\x0f%\x09\x14\x01\x1f\x09\x05\x01\x02\n\x04\x01\x02\x0b\x08\x01\x0c\x0c\x06\x01\x11\n\x03\x00\x11\x09\x00\x01\x1f\x09\x05\x01\x02\x0b\x08\x01*\n\x0b\x01\x11\x09\x02\x01\x02\x09\x05\x01\x0c\n\x07\x01\x11\x09\x02\x02\x1f\n\x05\x01\x02\x0b\x09\x01\x11\x0b\x01\x00\x11\n\x00\x01\x1f\n\x05\x01\x02\x0b\x09\x01\x11\x0b\x01\x00\x11\n\x00\x01\x1f\n\x05\x01\x02\x0b\x09\x01\x11\x0b\x01\x00\x11\n\x00\x01\x1f\n\x05\x01\x02\x0b\x06\x01\x0c\x0c\x04\x01\x0c\x0d\x08\x01\x0c\x0e\x09\x01\x0c\x0f\n\x01\x0c\x10\x0b\x01\x11\x0b\x06\x00\x11\n\x00\x01\x1f\n\x05\x01\x1f\x0c\x0c\x01#\x0b\x0c\x0d\x02\x0c\x04\x01\x02\x0d\x08\x01\x0c\x0e\x0e\x01\x11\x0c\x03\x00\x11\x0b\x00\x00\x11\n\x00\x01\x02\n\x04\x01\x02\x0b\x08\x01\x0c\x0c\x03\x01\x11\n\x03\x00\n\n\x00\x01\n\x02\x01\x01\x0d\x02\x1c\x19\xdb\x9fe\xe2b\xd1\xd6\x00;3w\x05#\xef\x19\xd1\xf8\xee\x0dM\x1e\xbc\xcc\xb8:\x90\x1e\x02\x01R\x00\x011\x02\x05\x88\xcar\xd0\x05\x02\x01A\x00\x03100\x00\x012\x00\x013\x00\x014\x00\x015\x02\x06\xe1\xf3\x1aOY\x0c\x02\x05\xa4\xb2\xe7\xd7\xff\x02\x019\x05\x02\x00\x18\x1b\x04\x01\x01\x0c\x05\x02\x01\x1f\x07\x03\x01#\x06\x07\x04\x02\x07\x02\x01\x0c\x09\x05\x01\x02\x0b\x03\x01\x0c\x0c\x06\x01\x17\n\x0b\x0c\x17\x08\x09\n\x11\x06\x03\x04$\x01\x16\x01\x02\n\x04\x01\x02\x0b\x05\x01\x02\x0c\x09\x01\x14\n\x0b\x0c\x02\x0b\x05\x01\x0c\x0c\x02\x01\x04\n\x0b\x0c\x02\x05\n\x01\x01\x06\x02\x0e\x02\x06\x04\x01\n\x06\x02\x01\n\x02\x01\x01\x05\x00\x011\x02\x06\x0d\xc6G\x93\xbfi\x02\x06\xdc\x90\x85^\xa8\xd4\x02\x03\xd0\xe3E\x02\x03`\xdc\xe3\x00\x00\x01\x00\x09\x1f\x05\x02\x01#\x04\x05\x03\x02\x05\x02\x01\x0c\x06\x04\x01\x0c\x07\x05\x01\x11\x04\x04\x02\x02\x03\x04\x01\n\x03\x02\x01\n\x02\x01\x01\x04\x02\x06J\x8f\x8c`\xfcm\x02\x04\x19\xc1@\x98\x02\x0c\xe5\xd8\x97\x00\xe3\x92\xb7\xe8\xcf\x17u\x03\x02\x02\xdd\x89\x00\x00\x02\x00\x16\x1b\x04\x01\x01\x0c\x05\x02\x01\x02\x07\x02\x01*\x06\x07\x01\x0c\x07\x02\x01\x12\x05\x10\x01\x02\x09\x04\x01\x02\n\x08\x01\x1f\x0b\x03\x01\x02\x0d\x02\x01\x02\x0e\x08\x01\x1c\x0c\x0d\x0e\x11\x0b\x02\x02\x14\x09\n\x0b%\x05\x08\x01\x1f\x06\x04\x01#\x05\x06\x05\x02\x06\x04\x01\x02\x07\x03\x01\x11\x05\x03\x00\n\x05\x00\x01\n\x02\x01\x01\x04\x00\x011\x02\x08\n\xddF\x8e\xa3g\xd1\xd2\x02\x05\xcf\x9c\x86F\xae\x02\x06\x9b\xd7u\xdd\x10\x9f\x00\x00\x01\x00\x05\x02\x03\x02\x01\x13\x03\x03\x01\x1d\x04\x02\x01\n\x04\x02\x01\n\x02\x01\x01\x00\x01\x00\x00\x07\x15\x03\x02\x01\x0c\x04\x02\x01\x04\x02\x03\x04)\x02\x02\x01\x15\x02\x02\x01\n\x02\x02\x01\n\x02\x01\x01\x01\x00\x011\x00\x01\x00\x02\x00\x00\x01\x16\x0c\x02\x02\x01\x1b\x03\x01\x01\x1e\x04\x00\x01\x19\x03\x04\x02\x0c\x04\x03\x01\x1f\x06\x04\x01\x0c\x07\x05\x01\x1e\x08\x00\x01\x11\x06\x00\x02\x02\x05\x06\x01\x0c\x06\x03\x01\x12\x04\x14\x01\x02\x09\x02\x01\x02\x0b\x03\x01\x02\x0c\x07\x01\x1c\n\x0b\x0c\x04\x08\x09\n\x02\x02\x08\x01%\x04\x0e\x01\x02\x04\x02\x01\n\x04\x02\x01\n\x02\x01\x01\x04\x00\x010\x00\x011\x02\x06\xc8\x98\x88O\xa8\xc8\x02\x01\xdb\x00\x00\x00"
local kHfJ2aLaTAymlhCz2rWPv1PCFBt0BKMm1SpIdyG7ed6UHxqPBgr6NBxpN6Tmn2HPFAmYoZKr4h=J9PhNFw0kPZfYTe9tasLB03hsCtjLo0Wza6CNerJuhb(BFEk5cIkGFAdyCe20BjMMfo1TgMbt2P5z0H1hWIMkDa)
local CFC77BdZbSDBYClsfb5mw8Xy4PkGe2sYulUhBtOpAA8wBVTI2gVhfgbmtL3N={}
CFC77BdZbSDBYClsfb5mw8Xy4PkGe2sYulUhBtOpAA8wBVTI2gVhfgbmtL3N["print"]=print
CFC77BdZbSDBYClsfb5mw8Xy4PkGe2sYulUhBtOpAA8wBVTI2gVhfgbmtL3N["select"]=select
CFC77BdZbSDBYClsfb5mw8Xy4PkGe2sYulUhBtOpAA8wBVTI2gVhfgbmtL3N["string"]=string
CFC77BdZbSDBYClsfb5mw8Xy4PkGe2sYulUhBtOpAA8wBVTI2gVhfgbmtL3N["table"]=table
CFC77BdZbSDBYClsfb5mw8Xy4PkGe2sYulUhBtOpAA8wBVTI2gVhfgbmtL3N["tostring"]=tostring
local function BzItRpmdurRrNi1guIJr10WBuYCbUzRzUCgpEtfNEz8zhbW2pY(s) local x=2166136261 for i=1,#s do x=bit32.bxor(x,string.byte(s,i)) x=bit32.bxor(x,bit32.lshift(x,13)) x=bit32.bxor(x,bit32.rshift(x,17)) x=bit32.bxor(x,bit32.lshift(x,5)) end return x end
if BzItRpmdurRrNi1guIJr10WBuYCbUzRzUCgpEtfNEz8zhbW2pY(BFEk5cIkGFAdyCe20BjMMfo1TgMbt2P5z0H1hWIMkDa)~=68417387 then return error('integrity check failed') end
return dwiWHhKbSj5CUSLbTrGMN5gZWS6kO8LUqPUEe2Yqa8ixRNKdY7D84TvPqS(kHfJ2aLaTAymlhCz2rWPv1PCFBt0BKMm1SpIdyG7ed6UHxqPBgr6NBxpN6Tmn2HPFAmYoZKr4h,CFC77BdZbSDBYClsfb5mw8Xy4PkGe2sYulUhBtOpAA8wBVTI2gVhfgbmtL3N)
end)(...)
