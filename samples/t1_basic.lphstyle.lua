-- This file was protcted by caca poopoo v3
return(function(...)local Ot=getfenv()local jx,I9=type,error local Mu=buffer local bh7=bit32 local Ztp=math local p4=table local fU=string local eWI={Mu.create,Mu.fromstring,Mu.len,Mu.readu8,Mu.readu16,Mu.readu32,Mu.readstring,Mu.writeu8,Mu.writeu16,Mu.writeu32,Mu,bh7.band,bh7.bxor,bh7.lshift,bh7.extract,bh7,Ztp.floor,Ztp,p4.pack,p4.unpack,p4.create,p4.move,p4.freeze,p4.isfrozen,p4,fU.byte,fU.sub,fU.gsub,fU.format,fU,type,tonumber,error,ipairs,next,getmetatable,rawget,getfenv,setfenv,pcall}local iQ=p4.freeze if jx(iQ)=='function'then iQ(eWI)end local function Jkq()if Mu.create~=eWI[1]or Mu.fromstring~=eWI[2]or Mu.len~=eWI[3]or Mu.readu8~=eWI[4]or bh7.band~=eWI[12]or bh7.bxor~=eWI[13]or Ztp.floor~=eWI[17]or fU.byte~=eWI[26]or Ot.type~=eWI[31]or Ot.pcall~=eWI[40]then I9('',0)end end Jkq() local function cQ(x) x=bit32.bxor(x,bit32.lshift(x,13)) x=bit32.bxor(x,bit32.rshift(x,17)) x=bit32.bxor(x,bit32.lshift(x,5)) return x end
local function Xs(s,ci) local st=bit32.bxor(1541804686,ci) st=cQ(cQ(st)) local t={} local bb=string.byte local ch=string.char for j=1,#s do st=cQ(st) t[j]=ch(bit32.bxor(bb(s,j),bit32.band(st,255))) end return table.concat(t) end

local function MqZ(yr,O1x)
local unpk=table.unpack or unpack
local function ON4(...) return {n=select('#',...),...} end
local function o3(pr,i)
local cc=pr.Zu if not cc then cc={} pr.Zu=cc end
local v=cc[i] if v==nil then
v=pr.Qr[i] if pr.Ru[i]==1 then v=Xs(v,i) end cc[i]=v end
return v end
local UD
local function yf(pr,U) return function(...) return UD(pr,U,...) end end
UD=function(pr,U,...)
local C=pr.xw local PR=pr.MO local np=pr.IU
local R={} local VA
local na=select('#',...) local ar={...}
for i=1,np do R[i]=ar[i] end
if pr.kD then local vn=na-np if vn<0 then vn=0 end VA={n=vn} for i=1,vn do VA[i]=ar[np+i] end end
local top=1 local pc=1
while true do
local ins=C[pc] pc=pc+1
local op=ins[1] local a=ins[2] local b=ins[3] local c=ins[4]
if op==8 then local f=R[a] local rs=ON4(f(R[a+1],R[a+2])) local f1=rs[1] if f1~=nil then R[a+2]=f1 for i=1,b do R[a+3+i-1]=rs[i] end pc=c end
elseif op==40 then R[a]=not R[b]
elseif op==38 then R[a]=R[b]/R[c]
elseif op==13 then R[a]=R[b]+R[c]
elseif op==31 then R[a]=#R[b]
elseif op==23 then R[a]=R[b][o3(pr,c)]
elseif op==15 then R[a]=R[b].v
elseif op==21 then R[a]=R[b]..R[c]
elseif op==10 then R[a]=R[b]
elseif op==18 then if R[a+2]==0 then error("'for' step is zero") end R[a]=R[a]-R[a+2] pc=b
elseif op==14 then R[a]=R[b]^R[c]
elseif op==35 then if b==-1 then for i=1,VA.n do R[a+i-1]=VA[i] end top=a+VA.n else for i=1,b do R[a+i-1]=VA[i] end end
elseif op==17 then R[a]=(R[b]~=R[c])
elseif op==41 then local nn=top-b local tt=R[a] for j=0,nn-1 do tt[c+j]=R[b+j] end
elseif op==43 then R[a]=U[b].v
elseif op==1 then if R[a] then pc=b end
elseif op==29 then R[a]=-R[b]
elseif op==2 then local st=R[a+2] R[a]=R[a]+st local idx=R[a] local lim=R[a+1] local go if st>=0 then go=idx<=lim else go=idx>=lim end if go then R[a+3]=idx pc=b end
elseif op==19 then O1x[o3(pr,b)]=R[a]
elseif op==16 then R[a].v=R[b]
elseif op==27 then for i=a,a+b do R[i]=nil end
elseif op==4 then R[a]=o3(pr,b)
elseif op==11 then R[a]=(b==1)
elseif op==6 then local nn if b==-1 then nn=top-a else nn=b end if nn==0 then return end local t={} for i=1,nn do t[i]=R[a+i-1] end return unpk(t,1,nn)
elseif op==28 then local f=R[a] local nn if b==-1 then nn=top-a-1 else nn=b end local rs=ON4(f(unpk(R,a+1,a+nn))) if c==-1 then local rn=rs.n for i=1,rn do R[a+i-1]=rs[i] end top=a+rn else for i=1,c do R[a+i-1]=rs[i] end end
elseif op==39 then R[a]=O1x[o3(pr,b)]
elseif op==26 then U[b].v=R[a]
elseif op==12 then R[a][R[b]]=R[c]
elseif op==30 then R[a][o3(pr,b)]=R[c]
elseif op==33 then R[a]=R[b]%R[c]
elseif op==36 then R[a]=(R[b]<=R[c])
elseif op==42 then R[a]=(R[b]<R[c])
elseif op==7 then local cp=PR[b] local ds=cp.r7O local ups={} for i=1,#ds do local d=ds[i] if d[1]==0 then ups[i]=R[d[2]] else ups[i]=U[d[2]] end end R[a]=yf(cp,ups)
elseif op==25 then R[a]=R[b]-R[c]
elseif op==5 then R[a]={}
elseif op==37 then R[a]=R[b]*R[c]
elseif op==34 then R[a]=R[b][R[c]]
elseif op==32 then pc=b
elseif op==20 then R[a]=(R[b]==R[c])
elseif op==3 then if not R[a] then pc=b end
elseif op==22 then local ob=R[b] R[a+1]=ob R[a]=ob[o3(pr,c)]
elseif op==24 then R[a]=R[b]//R[c]
elseif op==9 then local cv=R[b] local cl={} cl.v=cv R[a]=cl
end
end
end
return UD(yr,U or {},...)
end local function ren(B)
local pos=1 local byte=string.byte local sub=string.sub
local function u() local r=0 local p=1 while true do local c=byte(B,pos) pos=pos+1 if c<128 then r=r+c*p break else r=r+(c-128)*p p=p*128 end end return r end
local function dp()
local pr={}
pr.IU=u()
pr.kD=(byte(B,pos)~=0) pos=pos+1
local nc=u() local cd={} for i=1,nc do cd[i]={u(),u()-1,u()-1,u()-1} end pr.xw=cd
local nk=u() local K={} local KE={} for i=1,nk do local tg=byte(B,pos) pos=pos+1 local ln=u() local s=sub(B,pos,pos+ln-1) pos=pos+ln if tg==2 then K[i]=s KE[i]=1 else K[i]=tonumber(s) KE[i]=0 end end pr.Qr=K pr.Ru=KE
local npr=u() local PR={} for i=1,npr do PR[i]=dp() end pr.MO=PR
local nu=u() local U={} for i=1,nu do local kd=byte(B,pos) pos=pos+1 U[i]={kd,u()} end pr.r7O=U
return pr end
return dp() end local kDa="\x00\x01\x1f\x04\x02\x02\x01\x04\x03\x03\x01\n\x04\x02\x01\n\x06\x03\x01\x04\x07\x04\x01%\x05\x06\x07\x0d\x04\x04\x05'\x05\x05\x01\n\x06\x04\x01\x1c\x05\x02\x01\x07\x05\x02\x01'\x06\x05\x01\n\x07\x05\x01\x04\x08\x06\x01\x04\x09\x07\x01\x1c\x07\x03\x00\x1c\x06\x00\x01\x04\x06\x08\x01\x04\x08\x09\x01\x04\x09\n\x01\x15\x07\x08\x09\x15\x06\x06\x07'\x07\x05\x01\n\x08\x06\x01\n\n\x06\x01\x1f\x09\n\x01\x1c\x07\x03\x01\n\x07\x04\x01\n\x08\x06\x01\x06\x07\x03\x01\x06\x02\x01\x01\x09\x00\x0210\x00\x0220\x00\x012\x02\x05>bvt\x09\x00\x013\x00\x014\x02\x05a<\xb8\x85Q\x02\x01C\x02\x05\xd1F\x04\xcd\x06\x01\x02\x00\x05\n\x05\x02\x01\n\x06\x03\x01\x0d\x04\x05\x06\x06\x04\x02\x01\x06\x02\x01\x01\x00\x00\x00\x00" local yr=ren(kDa) local O1x={} O1x["print"]=print local function GWl(s) local x=2166136261 for i=1,#s do x=bit32.bxor(x,string.byte(s,i)) x=bit32.bxor(x,bit32.lshift(x,13)) x=bit32.bxor(x,bit32.rshift(x,17)) x=bit32.bxor(x,bit32.lshift(x,5)) end return x end
if GWl(kDa)~=583024538 then return error('',0) end
return MqZ(yr,O1x)end)(...)
