"""Match the QNX Screen child window hotspot to Chromium mouse events."""
from pathlib import Path
import subprocess
import tempfile

root = Path('.work/chromium-build/src')
source = (root/'ui/ozone/platform/qnx_screen/qnx_screen_event_source.cc').read_text()
def body(method):
    start = source.rindex('\n', 0, source.index('QnxScreenEventSource::'+method+'('))+1
    return source[start:source.index('\n}',start)+2]

fixture = r'''
#include "ui/ozone/platform/qnx_screen/qnx_screen_sizes.h"
#include "ui/ozone/platform/qnx_screen/qnx_cursor_layer.h"
#include "ui/ozone/platform/qnx_screen/qnx_pad_pointer.h"
#include "ui/ozone/platform/qnx_screen/qnx_wheel_batch.h"
#include <iostream>
#include <set>
struct Contact { int id,x,y; };
using screen_event_t = Contact;
using screen_device_t = void*;
enum { SCREEN_PROPERTY_DEVICE, SCREEN_PROPERTY_PRODUCT, SCREEN_PROPERTY_TOUCH_ID,
       SCREEN_PROPERTY_SOURCE_POSITION, SCREEN_EVENT_MTOUCH_TOUCH,
       SCREEN_EVENT_MTOUCH_MOVE, SCREEN_EVENT_MTOUCH_RELEASE };
int screen_get_event_property_pv(Contact,int,void**) { return -1; }
int screen_get_device_property_cv(void*,int,int,char*) { return -1; }
int screen_get_event_property_iv(Contact c,int key,int* v) {
  if(key==SCREEN_PROPERTY_TOUCH_ID) *v=c.id;
  else if(key==SCREEN_PROPERTY_SOURCE_POSITION) { v[0]=c.x; v[1]=c.y; }
  else return -1;
  return 0;
}
bool PadMouseEnabled() { return true; }
int64_t GestureTime(Contact) { return 2000; }

namespace base {
void MarkQnxProcessPumpActive() {}
struct TimeTicks {
  static TimeTicks Now() { return {}; }
  TimeTicks since_origin() const { return {}; }
  int64_t InMilliseconds() const { return 1000; }
};
}
namespace gfx {
struct Vector2d { int x,y; Vector2d(int x,int y):x(x),y(y) {} };
struct Point {
  int x, y;
  Point(int x, int y):x(x),y(y) {}
};
}
namespace ui {
enum EventType {ET_MOUSE_PRESSED,ET_MOUSE_RELEASED,ET_MOUSE_DRAGGED,ET_MOUSE_MOVED};
constexpr int EF_LEFT_MOUSE_BUTTON=1, EF_RIGHT_MOUSE_BUTTON=2, EF_PRECISION_SCROLLING_DELTA=4;
struct MouseWheelEvent {
  gfx::Vector2d delta;
  gfx::Point at;
  MouseWheelEvent(gfx::Vector2d d,gfx::Point p,gfx::Point,base::TimeTicks,int,int):delta(d),at(p){}
};
struct MouseEvent {
  EventType type;
  gfx::Point at;
  int button;
  MouseEvent(EventType type, gfx::Point at, gfx::Point, base::TimeTicks, int, int button)
      :type(type),at(at),button(button) {}
  void SetClickCount(int) {}
};
struct WindowManager {
  WindowManager* GetFirstWindow() { return this; }
  const char* group_name() { return "code"; }
  void* screen_window() { return this; }
  struct ScopedTarget { ~ScopedTarget() {} };
  ScopedTarget SetDispatchTarget(void*) { return {}; }
};
struct QnxScreenEventSource {
  using WheelBatch = QnxWheelBatch<screen_window_t>;
  WheelBatch wheel_;
  bool keypad_session_=true;
  std::set<int> unnamed_keypad_ids_;
  std::vector<MouseWheelEvent> wheels;
  void QueueWheel(WheelBatch);
  void FlushWheel();
  bool ProcessKeypad(Contact,int);
  void DispatchEvent(MouseWheelEvent* e) { wheels.push_back(*e); }
  WindowManager wm;
  WindowManager* window_manager_=&wm;
  QnxPadPointer pad_;
  QnxCursorLayer cursor_;
  bool mouse_enabled_=true, foreground_=true, pad_down_=false, pending_hover_=false;
  int64_t last_hover_ms_=0, pad_time_=0;
  int pad_clicks_=0, pad_button_=0, pad_x_=0, pad_y_=0;
  std::vector<MouseEvent> events;
  void PositionCursor();
  void PadMouse(int button, bool down);
  void DispatchEvent(MouseEvent* e) { events.push_back(*e); }
};
'''
checks = r'''
}
int main() {
  setenv("QNX_SCREEN_WIDTH","720",1);
  setenv("QNX_SCREEN_HEIGHT","720",1);
  for(int scale : {2,1}) {
    setenv("QNX_SCREEN_OUTPUT_WIDTH",scale==2?"1440":"720",1);
    setenv("QNX_SCREEN_OUTPUT_HEIGHT",scale==2?"1440":"720",1);
    Display screen;
    screen.stalled=false;
    display=&screen;
    ui::QnxScreenEventSource input;
    auto& pad=input.pad_;
    pad.Configure(720,720);
    size_t count=0;
    for (auto point : {gfx::Point(645,16),gfx::Point(0,0),gfx::Point(719,719),
                       gfx::Point(360,360),gfx::Point(18,107),gfx::Point(645,16)}) {
      pad.Relative(2*(point.x-pad.x()),2*(point.y-pad.y()));
      input.PadMouse(0,false);
      auto frame=screen.Wait(++count);
      auto aligned=[&](gfx::Point at){
        assert(at.x==point.x && at.y==point.y);
        assert((frame.x+1)*scale==at.x*scale && (frame.y+1)*scale==at.y*scale);
      };
      auto touch=[&](int type,int id,int dy=0){
        assert(input.ProcessKeypad({id,id*20,1610+dy},type));
      };
      for(int button : {ui::EF_LEFT_MOUSE_BUTTON,ui::EF_RIGHT_MOUSE_BUTTON}) {
        if(scale==1 && button==ui::EF_RIGHT_MOUSE_BUTTON) break;
        input.events.clear();
        if(scale==1) {
          input.PadMouse(button,true);
          input.PadMouse(button,false);
        } else {
          touch(SCREEN_EVENT_MTOUCH_TOUCH,1);
          if(button==ui::EF_RIGHT_MOUSE_BUTTON) {
            touch(SCREEN_EVENT_MTOUCH_TOUCH,2);
            touch(SCREEN_EVENT_MTOUCH_RELEASE,2);
          }
          touch(SCREEN_EVENT_MTOUCH_RELEASE,1);
        }
        assert(input.events.size()==2);
        for(int i=0;i<2;++i) {
          const auto& event=input.events[i];
          assert(event.type==(i?ui::ET_MOUSE_RELEASED:ui::ET_MOUSE_PRESSED));
          assert(event.button==button);
          aligned(event.at);
        }
      }
      if(scale==2) {
        input.wheels.clear();
        touch(SCREEN_EVENT_MTOUCH_TOUCH,1);
        touch(SCREEN_EVENT_MTOUCH_TOUCH,2);
        touch(SCREEN_EVENT_MTOUCH_MOVE,1,-40);
        touch(SCREEN_EVENT_MTOUCH_MOVE,2,-40);
        input.FlushWheel();
        touch(SCREEN_EVENT_MTOUCH_RELEASE,1);
        touch(SCREEN_EVENT_MTOUCH_RELEASE,2);
        assert(input.wheels.size()==1 && input.wheels[0].delta.y==-40);
        aligned(input.wheels[0].at);
        assert(input.events.size()==2);
      }
    }
    std::cout << "Panel " << 720*scale << ": overlay and mouse agree at "
              << (input.events.back().at.x*scale) << ","
              << (input.events.back().at.y*scale) << " and all edge points\n";
  }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    test = Path(tmp)/'target.cc'
    methods = ['PositionCursor','PadMouse','QueueWheel','FlushWheel','ProcessKeypad']
    test.write_text(fixture+'\n'.join(map(body,methods))+checks)
    binary = test.with_suffix('')
    subprocess.run(['c++','-std=c++17','-pthread','-Ibuild/test-screen','-I'+str(root),
                    '-Wall','-Wextra','-Werror',test,'-o',binary],check=True)
    subprocess.run([binary],check=True)
