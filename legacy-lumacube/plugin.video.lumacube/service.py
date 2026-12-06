"""Track playback initiated by LumaCube without blocking Kodi's UI thread."""
import json
import os
import queue
import sys
import threading
import time
import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

sys.path.insert(0,os.path.join(os.path.dirname(__file__),'resources','lib'))
from lumacube.accounts import Secrets, Transport
from lumacube.media import trakt_scrobble

addon=xbmcaddon.Addon()
profile=xbmcvfs.translatePath(addon.getAddonInfo('profile'))
os.makedirs(profile,exist_ok=True)
events=queue.Queue(maxsize=32)

def send_events():
    secrets=Secrets(profile)
    while True:
        event=events.get()
        if event is None: return
        try: trakt_scrobble(event[0],event[1],event[2],Transport(),secrets)
        except Exception as exc: xbmc.log('[LumaCube] Trakt scrobble: '+type(exc).__name__,xbmc.LOGWARNING)

threading.Thread(target=send_events,daemon=True,name='lumacube-scrobble').start()

class Tracker(xbmc.Player):
    def __init__(self):
        super().__init__(); self.item=None; self.progress=0; self.pending_resume=0
    def emit(self,action):
        if self.item and addon.getSetting('trakt_scrobble') == 'true':
            try: events.put_nowait((action,self.item,self.progress))
            except queue.Full: xbmc.log('[LumaCube] Trakt queue full',xbmc.LOGWARNING)
    def sample(self):
        try:
            total=self.getTotalTime()
            if total>0: self.progress=min(100,max(0,100*self.getTime()/total))
        except RuntimeError: pass
    def onAVStarted(self):
        window=xbmcgui.Window(10000); raw=window.getProperty('LumaCube.pending'); window.clearProperty('LumaCube.pending')
        try: data=json.loads(raw)
        except (ValueError,TypeError): self.item=None; return
        if time.time()-data.get('created',0)>60: self.item=None; return
        self.item=data.get('item'); self.progress=0
        resume=float((self.item or {}).get('resume_percent',0))
        self.pending_resume=resume if 0 < resume < 95 else 0
        self.resume_if_ready()
        self.emit('start')
    def resume_if_ready(self):
        if not self.pending_resume: return
        try:
            total=self.getTotalTime()
            if total>0:
                self.seekTime(total*self.pending_resume/100)
                self.progress=self.pending_resume
                self.pending_resume=0
        except RuntimeError: pass
    def onPlayBackPaused(self): self.sample(); self.emit('pause')
    def onPlayBackResumed(self): self.sample(); self.emit('start')
    def onPlayBackStopped(self): self.sample(); self.emit('stop'); self.item=None
    def onPlayBackEnded(self):
        if self.item: self.progress=100; self.emit('stop'); self.item=None
    def onPlayBackError(self): self.item=None

player=Tracker(); monitor=xbmc.Monitor()
while not monitor.waitForAbort(1):
    if player.item and player.isPlayingVideo():
        player.resume_if_ready()
        player.sample()
