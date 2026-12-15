"""Check the QNX commit wait and worker mask with controlled completions."""
from pathlib import Path
import tempfile
import subprocess

src = Path('.work/chromium-build/src')
worker = (src/'base/task/thread_pool/worker_thread.cc').read_text()
worker = worker.split('void WorkerThread::RunWorker() {',1)[1].split('#endif',1)[0].split('#if BUILDFLAG(IS_QNX)',1)[1]
host = (src/'cc/trees/layer_tree_host.cc').read_text()
commit = host.split('void LayerTreeHost::WaitForCommitCompletion(',1)[1].split('#if BUILDFLAG(IS_QNX)',1)[1].split('#else',1)[0]
pump = (src/'base/message_loop/message_pump_default.cc').read_text()
assert 'event_.TimedWait(remaining > Milliseconds(50)' in pump
sampler = (src/'base/debug/stack_trace_posix.cc').read_text().split('if (signal == SIGUSR2) {',1)[1].split('return;',1)[0]
assert 'dladdr' not in sampler and 'ssp' not in sampler and '_Unwind_Backtrace' not in sampler
fixture = r'''
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <unistd.h>
#define FROM_HERE 0
#define LOG(x) std::cerr
#define _NTO_TCTL_RUNMASK 4
long cores;
uintptr_t selected;
#define sysconf(key) ::cores
int ThreadCtl(int option,void* arg){
  assert(option==_NTO_TCTL_RUNMASK);
  selected=reinterpret_cast<uintptr_t>(arg);
  return 0;
}
void start(){
''' + worker + r'''
}
namespace base {
int Milliseconds(int value){return value;}
template<class T> T BindOnce(T work){return work;}
}
struct Queue {
  int wakes=0;
  bool HasImplThread(){return true;}
  Queue* ImplThreadTaskRunner(){return this;}
  template<class T>void PostTask(int,T task){++wakes;task();}
};
struct Event {
  int misses;
  bool TimedWait(int delay){
    assert(delay==100);
    return misses--==0;
  }
};
void verify(int misses,int wakes){
  Queue queue;
  Event event{misses};
  auto* task_runner_provider_=&queue;
  auto* commit_completion_event_=&event;
''' + commit + r'''
  assert(queue.wakes==wakes && event.misses==-1);
}
int main(){
  unsetenv("BB10_CODE_RUNTIME");
  cores=4; start(); assert(selected==0);
  setenv("BB10_CODE_RUNTIME","yes",1);
  cores=1; start(); assert(selected==0);
  cores=2; start(); assert(selected==1);
  cores=4; start(); assert(selected==7);
  verify(0,0);
  verify(1,1);
  verify(9,1);
  verify(20,3);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'frame'
    subprocess.run(['c++','-std=c++17','-x','c++','-','-o',exe],input=fixture,text=True,check=True)
    subprocess.run([exe],check=True,timeout=5)
print('Passed worker masks, immediate and delayed compositor completion, bounded wake rate')

# Exercise the exact timer guard with a stalled draw, a normal commit, a
# suspended source and scheduler shutdown. No synthetic frame acknowledgments.
scheduler = (src/'cc/scheduler/scheduler.cc').read_text()
guard = scheduler.split('void Scheduler::NotifyReadyToCommit(',1)[1].split('#if BUILDFLAG(IS_QNX)',1)[1].split('#endif',1)[0]
assert 'pending_commit_timer_.Stop();' in scheduler.split('client_->ScheduledActionCommit();',1)[0]
fixture = r'''
#include <cassert>
#include <cstdio>
#include <functional>
#define FROM_HERE 0
namespace base {
int Milliseconds(int value){return value;}
template<class T> T* Unretained(T* value){return value;}
template<class F,class T>auto BindOnce(F f,T* p){return std::bind(f,p);}
}
struct Timer {
  std::function<void()> fire;
  void Start(int,int delay,std::function<void()> action){
    assert(delay==300);
    fire=action;
  }
};
struct SchedulerStateMachine {
  enum class BeginMainFrameState { IDLE, READY_TO_COMMIT };
  bool paused=false, pending=true,ready=true;
  bool has_pending_tree(){return pending;}
  bool begin_frame_source_paused(){return paused;}
  BeginMainFrameState begin_main_frame_state(){
    return ready?BeginMainFrameState::READY_TO_COMMIT:BeginMainFrameState::IDLE;
  }
};
struct Scheduler {
  SchedulerStateMachine state_machine_;
  Timer pending_commit_timer_;
  bool stopped_=false;
  int redraw=0,transitions=0;
  void OnBeginFrameSourcePausedChanged(bool paused){
    assert(state_machine_.paused!=paused);
    state_machine_.paused=paused;
    transitions++;
  }
  void SetNeedsRedraw(){redraw++;}
  void ready(){
''' + guard + r'''
  }
};
int main(){
  Scheduler idle;
  idle.state_machine_.pending=false;
  idle.ready();
  assert(!idle.pending_commit_timer_.fire);
  for(int mode=0;mode<5;mode++){
    Scheduler s;
    s.ready();
    if(mode==1)s.stopped_=true;
    if(mode==2)s.state_machine_.pending=false;
    if(mode==3)s.state_machine_.paused=true;
    if(mode==4)s.state_machine_.ready=false;
    s.pending_commit_timer_.fire();
    assert(s.transitions==(mode==0?2:0));
    assert(s.redraw==(mode==0?1:0));
    assert(s.state_machine_.paused==(mode==3));
  }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'recovery'
    subprocess.run(['c++','-std=c++17','-x','c++','-','-o',exe],input=fixture,text=True,check=True)
    subprocess.run([exe],check=True,timeout=5)
print('Passed pending draw, early completion, pause, shutdown and stale timer checks')

web_frame = (src/'electron/shell/renderer/api/electron_api_web_frame.cc').read_text()
zoom = web_frame.split('double GetZoomLevel(v8::Isolate* isolate) {', 1)[1].split('\n  }', 1)[0]
local = zoom.split('#if BUILDFLAG(IS_QNX)', 1)[1].split('#else', 1)[0]
fixture = '''
#include <cassert>
struct ViewState {
  double level;
  double ZoomLevel() { return level; }
};
struct Frame {
  ViewState* view;
  Frame* GetWebFrame() { return this; }
  ViewState* View() { return view; }
};
double ReadZoom(Frame* render_frame) {
  double result = 0.0;
''' + local + '''
}
int main() {
  Frame frame{nullptr};
  assert(ReadZoom(&frame) == 0);
  ViewState state{-2.25};
  frame.view = &state;
  assert(ReadZoom(&frame) == -2.25);
  state.level = 1.5;
  assert(ReadZoom(&frame) == 1.5);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'zoom'
    subprocess.run(['c++','-std=c++17','-x','c++','-','-o',exe],input=fixture,text=True,check=True)
    subprocess.run([exe],check=True,timeout=5)
print('Passed local zoom changes and detached view without browser IPC')
