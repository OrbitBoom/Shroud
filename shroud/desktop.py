"""Letterboxed window and logical pointer coordinates; simulation stays 1280×800."""
import sys
from pathlib import Path
import pygame
from shroud import interface as UI

class Desktop:
    def __init__(self):
        info=pygame.display.Info()
        scale=min(1., max(.5,min((info.current_w-80)/1280,(info.current_h-100)/800)))
        self.windowed=(round(1280*scale),round(800*scale))
        self.browser = sys.platform == "emscripten"
        if self.browser:
            # CSS determines phone layout. Bound software pixel work independently of Retina scale.
            self.windowed = (768, 480)
        self.fullscreen=False
        self.window=pygame.display.set_mode(self.windowed,0 if self.browser else pygame.RESIZABLE)
        # An implicit format can inherit the window's alpha mask on macOS.
        # Use opaque RGB so the scaled frame fills the destination alpha before text is blended.
        self.canvas=pygame.Surface((1280,800),depth=32)
        icon=pygame.image.load(str(Path(__file__).resolve().parents[1] / 'assets/powerups/icon_lingering_echo.png'))
        pygame.display.set_icon(icon)
        self.layout()

    def layout(self):
        w,h=self.window.get_size()
        self.scale=min(w/1280,h/800)
        self.viewport=pygame.Rect(0,0,round(1280*self.scale),round(800*self.scale))
        self.viewport.center=(w//2,h//2)
        self.scaled_canvas = pygame.Surface(self.viewport.size, depth=self.canvas)

    def point(self,pos):
        return ((pos[0]-self.viewport.x)/self.scale,(pos[1]-self.viewport.y)/self.scale)

    def toggle_fullscreen(self):
        try:
            self.fullscreen = not self.fullscreen
            self.window=pygame.display.set_mode((0,0) if self.fullscreen else self.windowed,
                                               pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE)
        except pygame.error:
            self.fullscreen=False
            self.window=pygame.display.set_mode(self.windowed,pygame.RESIZABLE)
        self.layout()

    def events(self,events):
        result=[]
        for event in events:
            if event.type==pygame.VIDEORESIZE and not self.fullscreen and not self.browser:
                self.windowed=(max(960,event.w),max(600,event.h))
                self.window=pygame.display.set_mode(self.windowed,pygame.RESIZABLE)
                self.layout()
            elif event.type==pygame.KEYDOWN and event.key==pygame.K_F11:
                self.toggle_fullscreen()
            elif hasattr(event,'pos'):
                data=event.dict.copy();data['pos']=self.point(event.pos)
                result.append(pygame.event.Event(event.type,data))
            else: result.append(event)
        return result

    def begin(self):
        UI.TEXT_TARGET=self.canvas
        UI.TEXT_QUEUE.clear()

    def present(self):
        if self.viewport.size == self.canvas.get_size():
            self.window.blit(self.canvas, self.viewport)
        elif (self.browser and self.window.get_masks() == self.canvas.get_masks()
              and self.viewport.size == self.window.get_size()):
            pygame.transform.scale(self.canvas, self.viewport.size, self.window)
        else:
            self.window.fill(UI.INK)
            scale = pygame.transform.scale if sys.platform == "emscripten" else pygame.transform.smoothscale
            scale(self.canvas,self.viewport.size,self.scaled_canvas)
            self.window.blit(self.scaled_canvas,self.viewport)
        for message,pos,size,color,serif,center in UI.TEXT_QUEUE:
            image=UI.rendered(message,max(12,round(size*self.scale)),color,serif)
            point=(round(self.viewport.x+pos[0]*self.scale),round(self.viewport.y+pos[1]*self.scale))
            self.window.blit(image,image.get_rect(center=point) if center else point)
        UI.TEXT_TARGET=None
        pygame.display.flip()
