# launcher.py — Casio fx-CG100 fast 2-column 14-game launcher
try: import casioplot
except ImportError: casioplot = None
def _opt(n):
 try: return __import__(n)
 except ImportError: return None
gc,os,sys,time = _opt("gc"),_opt("os"),_opt("sys"),_opt("time")
K_UP,K_DN,K_LT,K_RT,K_OK,K_EX,K_BK = 14,34,23,25,24,95,22
GAMES = (
 ("snake","Snake",(40,195,70)),("2048","2048",(240,165,45)),("minesweeper","Minesweeper",(225,65,65)),("tetris","Tetris",(40,210,225)),
 ("checkers","Checkers 2P",(220,55,55)),("chess","Chess 2P",(240,205,55)),("pacman","Pac-Man",(245,215,40)),("donkey_kong","Donkey Kong",(230,85,45)),
 ("connect4","Connect4 2P",(60,130,240)),("breakout","Breakout",(235,110,45)),("pong","Pong 2P/1P",(235,235,245)),("dig_dug","Dig Dug",(220,145,55)),
 ("battleships","Battleship 2P",(55,165,230)),("space_invaders","Invaders",(110,235,95)))
BY_MOD = {}
for _m,_l,_c in GAMES: BY_MOD[_m] = (_l,_c)
HINT,BG,WHT,YLW,CYN = "D-Pad:Move OK:Play BACK:Exit",(18,22,30),(255,255,255),(240,210,45),(40,210,225)
def _rect(x,y,w,h,c):
 if not casioplot: return
 sp = casioplot.set_pixel
 for py in range(max(0,y),min(216,y+h)):
  for px in range(max(0,x),min(384,x+w)): sp(px,py,c)
def _frame(x,y,w,h,c): _rect(x,y,w,2,c); _rect(x,y+h-2,w,2,c); _rect(x,y+2,2,h-4,c); _rect(x+w-2,y+2,2,h-4,c)
def _box(x,y,w,h,bg,bd): _frame(x,y,w,h,bd); _rect(x+2,y+2,w-4,h-4,bg)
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
  _sleep(0.08)
def _loading_card(label,mod_name,pct):
 if not casioplot: return
 col = BY_MOD[mod_name][1] if mod_name in BY_MOD else CYN
 if pct<=40:
  _box(64,62,256,88,(22,28,42),col); _rect(66,64,252,5,col); _text(82,76,"LOADING GAME...",(185,195,215),"small")
  _text(82,94,label,WHT,"large"); _box(82,124,220,12,(14,18,28),(70,82,106))
 _rect(86,128,(212*pct)//100,4,col); casioplot.show_screen()
def _draw_item(games,idx,sel,fast=False):
 c,r = idx//7,idx%7; x,y = 8+c*186,26+r*24; act = (idx==sel)
 col = BY_MOD[games[idx][1]][1] if games[idx][1] in BY_MOD else CYN
 _frame(x,y,182,21,col if act else BG); fast and _rect(x+4,y+4,12,13,BG)
 _text(x+5,y+4,">" if act else " ",YLW if act else BG); _text(x+17,y+4,games[idx][0],YLW if act else WHT)
def _draw_cnt(sel,n): _rect(326,3,52,15,(28,36,54)); _text(330,5,str(sel+1)+"/"+str(n),(185,200,220),"small")
def _draw_all(games,sel,msg=HINT,clear=True):
 if clear and casioplot: casioplot.clear_screen()
 _rect(0,0 if clear else 22,384,216 if clear else 176,BG); _rect(0,0,384,22,(28,36,54)); _text(8,4,"CG100 Games"); _draw_cnt(sel,len(games))
 _rect(0,198,384,18,(24,30,44)); _text(8,201,msg,(200,200,208),"small")
 for i in range(len(games)): _draw_item(games,i,sel)
 casioplot and casioplot.show_screen()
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
 cd,games = _find_games(); sel,lk,n = 0,0,len(games); _boot_splash(); _draw_all(games,sel,HINT,clear=not casioplot)
 while games:
  k = casioplot.getkey() if (casioplot and hasattr(casioplot,"getkey")) else None
  if not k or k<=0:
   lk = 0
   if not casioplot: break
   _sleep(0.015); continue
  if k==lk: _sleep(0.015); continue
  lk,pv = k,sel
  if k==K_UP: sel = (sel-1)%n
  elif k==K_DN: sel = (sel+1)%n
  elif k==K_LT or k==K_RT: sel = sel+7 if sel+7<n else (sel-7 if sel>=7 else sel)
  elif k==K_OK or k==K_EX: _draw_all(games,sel,_launch(cd,games[sel][0],games[sel][1]),clear=True); lk = K_BK
  elif k==K_BK: break
  if sel!=pv:
   _draw_item(games,pv,sel,True); _draw_item(games,sel,sel,True); _draw_cnt(sel,n); casioplot and casioplot.show_screen()
if __name__=="__main__" or casioplot: main()
