# launcher.py — Casio fx-CG100 14-game launcher
try: import casioplot
except ImportError: casioplot = None
def _opt(n):
 try: return __import__(n)
 except ImportError: return None
gc,os,sys,time = _opt("gc"),_opt("os"),_opt("sys"),_opt("time")
K_UP,K_DN,K_OK,K_EX,K_BK,VIS = 14,34,24,95,22,7
GAMES = (
 ("snake","Snake",(40,195,70)),("2048","2048",(240,165,45)),("minesweeper","Minesweeper",(225,65,65)),("tetris","Tetris",(40,210,225)),
 ("checkers","Checkers (2P)",(220,55,55)),("chess","Chess (2P)",(240,205,55)),("pacman","Pac-Man",(245,215,40)),("donkey_kong","Donkey Kong",(230,85,45)),
 ("connect4","Connect 4 (2P)",(60,130,240)),("breakout","Breakout",(235,110,45)),("pong","Pong (2P/Solo)",(235,235,245)),("dig_dug","Dig Dug",(220,145,55)),
 ("battleships","Battleships (2P)",(55,165,230)),("space_invaders","Space Invaders",(110,235,95)))
BY_MOD = {}
for _m,_l,_c in GAMES: BY_MOD[_m] = (_l,_c)
HINT,BG,WHT,YLW,CYN = "UP/DN:Move OK:Play BACK:Exit",(18,22,30),(255,255,255),(240,210,45),(40,210,225)
def _rect(x,y,w,h,c):
 if not casioplot: return
 sp = casioplot.set_pixel
 for py in range(max(0,y),min(216,y+h)):
  for px in range(max(0,x),min(384,x+w)): sp(px,py,c)
def _box(x,y,w,h,bg,bd): _rect(x,y,w,h,bd); _rect(x+2,y+2,w-4,h-4,bg)
def _text(x,y,s,c=WHT,sz="medium"): casioplot and casioplot.draw_string(max(0,min(383,x)),max(0,min(215,y)),str(s),c,sz)
def _sleep(s): time and hasattr(time,"sleep") and time.sleep(s)
def _gc(): gc and hasattr(gc,"collect") and gc.collect()
def _find_games():
 if os and hasattr(os,"listdir"):
  for d in ("content","games/content","/games/content","."):
   try:
    f = [x[:-3] for x in os.listdir(d) if x.endswith(".py") and x[:-3] in BY_MOD]
    if f: return d,[(l,m) for m,l,_ in GAMES if m in f]
   except Exception: pass
 return "content",[(l,m) for m,l,_ in GAMES]
def _boot_splash():
 if not casioplot: return
 casioplot.clear_screen(); _rect(0,0,384,216,BG); cols = (CYN,YLW,(225,70,140),(40,195,70))
 for i in range(4): _rect(44+i*74,42,70,4,cols[i]); _rect(44+i*74,170,70,4,cols[i])
 _box(44,52,296,112,(24,30,46),CYN); _text(114,68,"CG100 ARCADE",YLW,"large")
 _text(96,96,"14-IN-1 MICROPYTHON SUITE",(180,220,240),"small"); _box(84,124,216,14,(14,18,28),(70,88,118)); casioplot.show_screen()
 for s in range(1,5):
  _rect(88,128,s*52,6,CYN if s<4 else (40,195,70)); casioplot.show_screen()
  gk = casioplot.getkey() if hasattr(casioplot,"getkey") else 0
  if gk and gk>0: break
  _sleep(0.11)
def _loading_card(label,mod_name,pct):
 if not casioplot: return
 col = BY_MOD[mod_name][1] if mod_name in BY_MOD else CYN
 if pct<=40:
  _box(64,62,256,88,(22,28,42),col); _rect(66,64,252,5,col); _text(82,76,"LOADING GAME...",(185,195,215),"small")
  _text(82,94,label,WHT,"large"); _box(82,124,220,12,(14,18,28),(70,82,106))
 _rect(86,128,(212*pct)//100,4,col); casioplot.show_screen()
def _draw_row(games,idx,sel,top):
 s = idx-top
 if 0<=s<VIS:
  y = 26+s*24; _rect(24,y,336,22,(45,95,170) if idx==sel else BG)
  _text(34,y+4,("> " if idx==sel else "  ")+games[idx][0],YLW if idx==sel else WHT)
def _draw_hdr(sel,n): _rect(0,0,384,22,(28,36,54)); _text(8,4,"CG100 Games"); _text(320,5,str(sel+1)+"/"+str(n),(185,200,220),"small")
def _draw_list(games,sel,top):
 _rect(24,26,336,VIS*24,BG)
 for i in range(top,min(len(games),top+VIS)): _draw_row(games,i,sel,top)
def _draw_all(games,sel,top,msg=HINT,clear=True):
 if clear and casioplot: casioplot.clear_screen()
 _rect(0,0 if clear else 22,384,216 if clear else 176,BG); _draw_hdr(sel,len(games)); _rect(0,198,384,18,(24,30,44)); _text(8,201,msg,(200,200,208),"small"); _draw_list(games,sel,top)
 if casioplot: casioplot.show_screen()
def _launch(cd,label,m):
 _loading_card(label,m,35); _gc()
 if sys and hasattr(sys,"path") and cd not in sys.path: sys.path.insert(0,cd)
 loaded,mod = None,None
 for t in (m,"content."+m,"games.content."+m):
  try: loaded,mod = t,__import__(t,None,None,["main"]); break
  except ImportError: pass
 if mod is None: return "Put "+m+".py beside launcher"
 try:
  if not getattr(mod,"_cg100_ran",False) and hasattr(mod,"main"): _loading_card(label,m,100); mod.main()
  mod._cg100_ran = False
 finally:
  if sys and hasattr(sys,"modules") and loaded in sys.modules: del sys.modules[loaded]
  _gc()
 return HINT
def main():
 cd,games = _find_games(); sel,top,lk = 0,0,0; _boot_splash(); _draw_all(games,sel,top,HINT,clear=not casioplot)
 while games:
  k = casioplot.getkey() if (casioplot and hasattr(casioplot,"getkey")) else None
  if not k or k<=0:
   lk = 0
   if not casioplot: break
   _sleep(0.02); continue
  if k==lk: _sleep(0.02); continue
  lk,pv,pt = k,sel,top
  if k==K_UP: sel = (sel-1)%len(games)
  elif k==K_DN: sel = (sel+1)%len(games)
  elif k==K_OK or k==K_EX: _draw_all(games,sel,top,_launch(cd,games[sel][0],games[sel][1]),clear=True); lk = K_BK
  elif k==K_BK: break
  top = sel if sel<top else (sel-VIS+1 if sel>=top+VIS else top)
  if sel!=pv:
   _draw_hdr(sel,len(games)); (_draw_list(games,sel,top) if top!=pt else (_draw_row(games,pv,sel,top),_draw_row(games,sel,sel,top)))
   casioplot and casioplot.show_screen()
if __name__=="__main__" or casioplot: main()
