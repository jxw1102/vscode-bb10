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
#include <map>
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
bool mouse_mode = true;
bool PadMouseEnabled() { return mouse_mode; }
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
#define QNX_TRACE_FMT(...)
void* ReadEventWindow(Contact) { return display; }
int screen_get_window_property_iv(void*,int,int*) { return 0; }
using Callback = bool(*)(int,int,int);
Callback GetQnxScreenTouchCallback() { return nullptr; }
void NotifyQnxScreenTouchGesture(bool,bool) {}
enum class EventPointerType { kTouch };
struct PointerDetails { PointerDetails(EventPointerType,int,float,float,float) {} };
enum EventType {ET_TOUCH_PRESSED,ET_TOUCH_RELEASED,ET_TOUCH_MOVED,ET_TOUCH_CANCELLED,ET_MOUSE_PRESSED,ET_MOUSE_RELEASED,ET_MOUSE_DRAGGED,ET_MOUSE_MOVED};
constexpr int EF_LEFT_MOUSE_BUTTON=1, EF_RIGHT_MOUSE_BUTTON=2, EF_PRECISION_SCROLLING_DELTA=4;
struct TouchEvent {
  EventType type;
  TouchEvent(EventType t,gfx::Point,base::TimeTicks,PointerDetails):type(t) {}
};
struct MouseWheelEvent {
  gfx::Vector2d delta;
  gfx::Point at;
  MouseWheelEvent(gfx::Vector2d d,gfx::Point p,gfx::Point,base::TimeTicks,int,int):delta(d),at(p){}
};
enum class DomCode { ARROW_LEFT, ARROW_RIGHT, ARROW_UP, ARROW_DOWN };
enum { ET_KEY_PRESSED, ET_KEY_RELEASED };
using KeyboardCode = int;
using DomKey = int;
bool DomCodeToNonPrintableDomKey(DomCode code,DomKey* key,KeyboardCode* kc) {
  *key=*kc=static_cast<int>(code);
  return true;
}
struct KeyEvent {
  int type;
  DomCode code;
  KeyEvent(int t,int,DomCode c,int flags,int,base::TimeTicks):type(t),code(c) {
    assert(!flags);
  }
};
struct MouseEvent {
  EventType type;
  gfx::Point at;
  int button, flags;
  MouseEvent(EventType type, gfx::Point at, gfx::Point, base::TimeTicks, int flags, int button)
      :type(type),at(at),button(button),flags(flags) {}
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
  bool ProcessKeypad(screen_event_t,int);
  void DispatchEvent(MouseWheelEvent* e) { wheels.push_back(*e); }
  WindowManager wm;
  WindowManager* window_manager_=&wm;
  QnxPadPointer pad_;
  QnxScreenSwipe swipe_;
  struct Contact { void* window; int x,y; };
  std::map<int,Contact> contacts_;
  std::vector<EventType> touches;
  void DispatchEvent(TouchEvent* e) { touches.push_back(e->type); }
  void CancelContact(int);
  void ProcessTouchEvent(screen_event_t,int);
  QnxCursorLayer cursor_;
  bool mouse_enabled_=true, foreground_=true, pad_down_=false, pending_hover_=false;
  int64_t last_hover_ms_=0, pad_time_=0;
  int pad_clicks_=0, pad_button_=0, pad_x_=0, pad_y_=0;
  std::vector<KeyEvent> keys;
  void DispatchEvent(KeyEvent* e) { keys.push_back(*e); }
  std::vector<MouseEvent> events;
  bool joystick_down_=false;
  void UpdatePadButton();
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
    {
      setenv("BB10_OBSIDIAN_INPUT","1",1);
      setenv("BB10_CODE_TOUCH_SCROLL","1",1);
      ui::QnxScreenEventSource test;
      test.ProcessTouchEvent({1,30,30},SCREEN_EVENT_MTOUCH_TOUCH);
      test.ProcessTouchEvent({1,40,40},SCREEN_EVENT_MTOUCH_TOUCH);
      test.ProcessTouchEvent({1,40,40},SCREEN_EVENT_MTOUCH_RELEASE);
      test.ProcessTouchEvent({1,40,40},SCREEN_EVENT_MTOUCH_RELEASE);
      test.ProcessTouchEvent({2,20,20},SCREEN_EVENT_MTOUCH_TOUCH);
      test.ProcessTouchEvent({2,20,60},SCREEN_EVENT_MTOUCH_MOVE);
      test.ProcessTouchEvent({2,20,60},SCREEN_EVENT_MTOUCH_RELEASE);
      assert(test.contacts_.empty());
      assert((test.touches==std::vector<ui::EventType>{
        ui::ET_TOUCH_PRESSED,ui::ET_TOUCH_CANCELLED,ui::ET_TOUCH_PRESSED,
        ui::ET_TOUCH_RELEASED,ui::ET_TOUCH_PRESSED,ui::ET_TOUCH_CANCELLED}));
      unsetenv("BB10_OBSIDIAN_INPUT");
      unsetenv("BB10_CODE_TOUCH_SCROLL");
    }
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
        mouse_mode=false;
        setenv("BB10_CODE_TOUCH_SCROLL","1",1);
        pad.TouchTarget(240,420);
        pad.TouchTarget(390,710);
        touch(SCREEN_EVENT_MTOUCH_TOUCH,3);
        touch(SCREEN_EVENT_MTOUCH_RELEASE,3);
        touch(SCREEN_EVENT_MTOUCH_TOUCH,4);
        touch(SCREEN_EVENT_MTOUCH_MOVE,4,-40);
        touch(SCREEN_EVENT_MTOUCH_RELEASE,4);
        input.FlushWheel();
        assert(input.wheels.size()==2 && input.wheels[1].delta.y==-40);
        assert(input.wheels[1].at.x==240 && input.wheels[1].at.y==420);
        assert(pad.x()==point.x && pad.y()==point.y);
        input.keys.clear();
        for(int tap=0;tap<2;++tap) {
          touch(SCREEN_EVENT_MTOUCH_TOUCH,6);
          touch(SCREEN_EVENT_MTOUCH_RELEASE,6);
        }
        touch(SCREEN_EVENT_MTOUCH_TOUCH,6);
        touch(SCREEN_EVENT_MTOUCH_MOVE,6,-65);
        touch(SCREEN_EVENT_MTOUCH_RELEASE,6);
        assert(input.keys.size()==4);
        for(int i=0;i<4;i++) {
          assert(input.keys[i].type==(i%2 ? ui::ET_KEY_RELEASED : ui::ET_KEY_PRESSED));
          assert(input.keys[i].code==ui::DomCode::ARROW_UP);
        }
        input.FlushWheel();
        assert(input.wheels.size()==2);
        pad.Cancel();
        mouse_mode=true;
        aligned(input.wheels[0].at);
        assert(input.events.size()==2);
      }
    }
    std::cout << "Panel " << 720*scale << ": overlay and mouse agree at "
              << (input.events.back().at.x*scale) << ","
              << (input.events.back().at.y*scale) << " and all edge points\n";
    input.events.clear();
    // A held button spans contacts. A physical click must not release it.
    setenv("BB10_PAD_HOLD","1",1);
    input.UpdatePadButton();
    input.UpdatePadButton();
    assert(input.events.size()==1 && input.events[0].type==ui::ET_MOUSE_PRESSED);
    auto start=input.events[0].at;
    for(int id : {1,2}) {
      input.ProcessKeypad({id,40,1610},SCREEN_EVENT_MTOUCH_TOUCH);
      input.ProcessKeypad({id,40,1610},SCREEN_EVENT_MTOUCH_RELEASE);
    }
    assert(input.events.size()==1);
    pad.Relative(40,20);
    input.PadMouse(0,false);
    assert(input.events.size()==2 && input.events.back().type==ui::ET_MOUSE_DRAGGED);
    assert(input.events.back().flags==ui::EF_LEFT_MOUSE_BUTTON);
    assert(input.events.back().at.x!=start.x);
    input.joystick_down_=true;
    unsetenv("BB10_PAD_HOLD");
    input.UpdatePadButton();
    assert(input.events.size()==2);
    input.joystick_down_=false;
    input.UpdatePadButton();
    input.UpdatePadButton();
    assert(input.events.size()==3 && input.events.back().type==ui::ET_MOUSE_RELEASED);
    assert(input.events.back().at.x==pad.x() && input.events.back().at.y==pad.y());
  }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    test = Path(tmp)/'target.cc'
    methods = ['CancelContact','ProcessTouchEvent','UpdatePadButton','PositionCursor','PadMouse','QueueWheel','FlushWheel','ProcessKeypad']
    test.write_text(fixture+'\n'.join(map(body,methods))+checks)
    binary = test.with_suffix('')
    subprocess.run(['c++','-std=c++17','-pthread','-Ibuild/test-screen','-I'+str(root),
                    '-Wall','-Wextra','-Werror',test,'-o',binary],check=True)
    subprocess.run([binary],check=True)
