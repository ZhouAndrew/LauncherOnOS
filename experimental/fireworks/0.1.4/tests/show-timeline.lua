-- Actor behavior is mocked. The interpreter and map script are real.
local now,order=0,0
local queue,actors,messages,debugs={},{},{},{}
local counts={drops=0,ignitions=0,rockets=0,returns=0}
local peak=0
local function schedule(d,f) order=order+1; table.insert(queue,{t=now+d,f=f,o=order}) end
local function run()
 local steps=0
 while #queue>0 do
  table.sort(queue,function(a,b) return a.t==b.t and a.o<b.o or a.t<b.t end)
  local q=table.remove(queue,1); now=q.t;q.f(); steps=steps+1
  assert(steps<20000,"runaway event loop")
 end
end
local function active(kind)
 local n=0
 for _,a in ipairs(actors) do if a.Type==kind and a.IsInWorld and not a.IsDead then n=n+1 end end
 return n
end
local function pos(x,y) return {X=x,Y=y,Z=0} end
CPos={New=pos};Angle={North=0,East=768};DateTime={Seconds=function(x) return math.floor(x*25) end}
Map={CenterOfCell=function(p) return pos(p.X,p.Y) end};Camera={}
local neutral={Name="Neutral"}
Player={GetPlayer=function(n) assert(n=="Neutral");return neutral end}
Media={DisplayMessage=function(s) assert(type(s)=="string");table.insert(messages,s) end,Debug=function(s) table.insert(debugs,s);print(s) end}
local function invoke(a,key) for _,f in ipairs(a[key] or {}) do f(a) end end
Trigger={AfterDelay=schedule,OnAddedToWorld=function(a,f) a.added=a.added or {};table.insert(a.added,f) end,OnKilled=function(a,f) a.killed=a.killed or {};table.insert(a.killed,f) end}
Actor={}
function Actor.Create(kind,world,init)
 assert(init.Owner==neutral)
 local p=init.Location or pos(48,47)
 if world then assert(p.X>=1 and p.X<=124 and p.Y>=1 and p.Y<=160) end
 local a={Type=kind,IsInWorld=world,IsDead=false,Location=p,CenterPosition=pos(p.X,p.Y),load={},busy=now,PassengerCount=0}
 table.insert(actors,a)
 function a.Destroy() assert(a.IsInWorld and not a.IsDead);a.IsInWorld=false end
 function a.LoadPassenger(b) assert(kind=="showplane" and b.Type=="showbarl" and not b.IsInWorld);table.insert(a.load,b);a.PassengerCount=#a.load end
 function a.Paradrop(where)
  assert(kind=="showplane" and #a.load==6);a.busy=now+6*25
  for i,b in ipairs(a.load) do
   local barrel=b;local p=pos(where.X+i-3,where.Y)
   schedule(3*25+i*5,function()
    barrel.Location=p;barrel.CenterPosition={X=p.X,Y=p.Y,Z=2560};barrel.IsInWorld=true
    counts.drops=counts.drops+1;invoke(barrel,"added")
    schedule(3*25,function() barrel.CenterPosition.Z=0 end)
   end)
  end
 end
 function a.Move(where)
  local d=math.max(now,a.busy)-now+5*25;a.busy=now+d
  schedule(d,function() if a.IsInWorld then assert(where.X==DropEntry.Location.X and where.Y==DropEntry.Location.Y,"wrong return");counts.returns=counts.returns+1;a.Location=where end end)
 end
 function a.CallFunc(fn) schedule(math.max(0,a.busy-now)+1,fn) end
 function a.Attack(b,allow,force)
  assert(a.IsInWorld and b.IsInWorld and b.CenterPosition.Z==0 and force==true)
  if kind=="showfuse" then assert(b.Type=="showbarl") elseif kind=="showrocket" then assert(b.Type=="showrockettarget") else error("unapproved attack") end
  schedule(kind=="showrocket" and 50 or 25,function()
   assert(b.IsInWorld and not b.IsDead);b.IsDead=true;b.IsInWorld=false
   if kind=="showrocket" then counts.rockets=counts.rockets+1 else counts.ignitions=counts.ignitions+1 end
   invoke(b,"killed")
  end)
 end
 if kind=="flare" then peak=math.max(peak,active("flare")) end
 return a
end
local function wp(x,y) return {Location=pos(x,y),CenterPosition=pos(x,y)} end
ShowCenter=wp(63,74);DropEntry=wp(2,47);DropTarget=wp(48,47);DropExit=DropEntry;BitmapAnchor=wp(63,40);RocketStage=wp(63,48)
dofile(assert(os.getenv("FIREWORKS_SCRIPT")));WorldLoaded();run()
assert(counts.drops==6 and counts.ignitions==6 and counts.rockets==3 and counts.returns==1)
assert(debugs[#debugs]:find("COMPLETE dropped=6 landed=6 ignited=6 rocketHits=3 textEntries=4",1,true))
assert(messages[#messages]:find("Thank you!",1,true))
for _,kind in ipairs({"flare","showplane","showbarl","showfuse","showrocket","showrockettarget"}) do assert(active(kind)==0,kind) end
print("PASS 01: complete timeline, 6 dropped/landed/ignited, 3 rocket hits, same-entry return, clean finish")
local done=false
assert(ShowTextSequence(string.rep("世界",9).."？！",BitmapAnchor,{hold=1,onComplete=function() done=true end})==19);run();assert(done and active("flare")==0)
print("PASS 02: 19-entry pagination within map and cleanup")
done=false;assert(ShowTextSequence("",BitmapAnchor,{onComplete=function() done=true end})==0 and done)
print("PASS 03: empty text")
local n=#messages
assert(ShowTextSequence("你！好?🌟",BitmapAnchor,{hold=1})==3);run()
assert(messages[n+1]=="你！" and messages[n+2]=="好?" and messages[n+3]=="🌟" and active("flare")==0)
print("PASS 04: UTF-8, Chinese and ASCII punctuation, unknown glyph fallback")
local replaced=false;done=false
ShowTextSequence("新年快乐",BitmapAnchor,{hold=3,onComplete=function() replaced=true end})
ShowTextSequence("你好",BitmapAnchor,{hold=5,onComplete=function() done=true end});run()
assert(not replaced and done and active("flare")==0)
print("PASS 05: interruption and long-duration cleanup")
print("PASS 06: native Lua 5.1 interpreter, peak live mock flares="..peak)
ShowTextSequence("新",BitmapAnchor,{hold=1,pixelStyle="unit"});assert(active("showpixelunit")>0);run();assert(active("showpixelunit")==0)
print("PASS 07: harmless static unit glyph and cleanup")
ShowTextSequence("新年",BitmapAnchor,{hold=100,pixelStyle="unit"})
local unitCount,minX,maxX,minY,maxY=0,9999,0,9999,0
for _,a in ipairs(actors) do
 if a.Type=="showpixelunit" and a.IsInWorld and not a.IsDead then
  unitCount=unitCount+1; minX=math.min(minX,a.Location.X); maxX=math.max(maxX,a.Location.X)
  minY=math.min(minY,a.Location.Y); maxY=math.max(maxY,a.Location.Y)
 end
end
assert(unitCount>0 and minX>=1 and maxX<=124 and minY>=1 and maxY<=160)
run();assert(active("showpixelunit")==0)
print("PASS 08: bitmap unit pixels are placed inside map bounds and cleaned")
