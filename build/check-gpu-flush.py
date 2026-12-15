"""Run Chromium's patched VerifyFlush against a controlled BB10 channel."""
from pathlib import Path
import tempfile
import subprocess

source = Path('.work/chromium-build/src/gpu/ipc/client/gpu_channel_host.cc').read_text()
start = source.index('void GpuChannelHost::VerifyFlush(')
end = source.index('void GpuChannelHost::EnqueuePendingOrderingBarrier', start)
method = source[start:end]
assert 'AutoUnlock' in method and 'TimedWait' in method
fixture = r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <functional>
#include <iostream>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>
using namespace std::chrono_literals;
#define BUILDFLAG(x) 1
#define FROM_HERE 0
#define LOG(x) std::cerr
using AutoLock = std::lock_guard<std::mutex>;
template<class T> using scoped_refptr = std::shared_ptr<T>;

namespace base {
struct AutoUnlock {
  std::mutex& m;
  explicit AutoUnlock(std::mutex& m):m(m){m.unlock();}
  ~AutoUnlock(){m.lock();}
};
struct WaitableEvent {
  std::mutex m;
  std::condition_variable cv;
  bool done=false;
  void Signal(){AutoLock lock(m); done=true; cv.notify_all();}
  bool TimedWait(std::chrono::microseconds d){
    std::unique_lock lock(m);
    return cv.wait_for(lock,d,[&]{return done;});
  }
};
constexpr auto Seconds(int s){return s*100ms;}
constexpr auto Milliseconds(int ms){return ms*200us;}
template<class T> struct RefCountedData { T data; };
template<class T> auto MakeRefCounted(){return std::make_shared<T>();}
template<class T> auto Unretained(T* value){return value;}
template<class F,class... Args> auto BindOnce(F f,Args... args){return std::bind(f,args...);}
}
struct Listener { bool closed=false; void Close(){closed=true;} };
struct Tracker {
  std::atomic<bool> lost=false;
  void OnDisconnectedFromGpuProcess(){lost=true;}
};
struct IO {
  bool reject=false, on_io=false;
  bool RunsTasksInCurrentSequence(){return on_io;}
  bool PostTask(int,std::function<void()> callback){
    if(reject)return false;
    callback();
    return true;
  }
};
namespace mojom {
struct GpuChannel {
  std::mutex m;
  std::condition_variable cv;
  std::vector<std::function<void()>> callbacks;
  bool disconnected=false;
  int sync=0;
  void Flush(){sync++;}
  void Flush(std::function<void()> cb){
    AutoLock lock(m);
    callbacks.push_back(std::move(cb));
    cv.notify_all();
  }
  std::function<void()> reply(size_t index){
    std::unique_lock lock(m);
    assert(cv.wait_for(lock,1s,[&]{return callbacks.size()>index;}));
    return callbacks[index];
  }
};
}
namespace mojo {
struct SyncCallRestrictions{struct ScopedAllowSyncCall{};};
template<class T> struct SharedAssociatedRemote {
  auto operator->() const {return channel.get();}
  void Disconnect(){channel->disconnected=true;}
  std::shared_ptr<T> channel=std::make_shared<T>();
};
}
struct GpuChannelHost {
  std::mutex context_lock_;
  unsigned verified_deferred_message_id_=0,flushed_deferred_message_id_=5;
  void InternalFlush(uint32_t){}
  mojo::SharedAssociatedRemote<mojom::GpuChannel> gpu_channel_;
  auto& GetGpuChannel(){return *gpu_channel_.channel;}
  std::unique_ptr<IO> io_thread_=std::make_unique<IO>();
  std::unique_ptr<Tracker> connection_tracker_=std::make_unique<Tracker>();
  std::unique_ptr<Listener> listener_=std::make_unique<Listener>();
  bool IsLost(){return connection_tracker_->lost;}
  void VerifyFlush(uint32_t);
};
''' + method + r'''
int main(){
  {
    // Drop both initial replies. A new ordered fence must unblock drawing.
    GpuChannelHost host;
    auto& gpu=host.GetGpuChannel();
    std::thread draw([&]{host.VerifyFlush(5);});
    auto retry=gpu.reply(2);
    {
      AutoLock lock(host.context_lock_);
      assert(host.verified_deferred_message_id_==0 && !host.IsLost());
    }
    retry();
    draw.join();
    assert(host.verified_deferred_message_id_==5 && !host.IsLost());
    gpu.reply(0)();
    gpu.reply(1)();
  }
  {
    GpuChannelHost host;
    auto& gpu=host.GetGpuChannel();
    std::thread first([&]{host.VerifyFlush(5);});
    auto delayed=gpu.reply(0);
    {
      // A canvas on another thread must be able to queue a newer flush.
      AutoLock lock(host.context_lock_);
      host.flushed_deferred_message_id_=9;
      assert(host.verified_deferred_message_id_==0);
    }
    std::thread second([&]{host.VerifyFlush(9);});
    gpu.reply(1)();
    second.join();
    delayed();
    first.join();
    assert(host.verified_deferred_message_id_==9 && !host.IsLost());
    host.VerifyFlush(9);
    assert(gpu.callbacks.size()==2 && gpu.sync==0);
  }
  {
    GpuChannelHost host;
    std::thread first([&]{host.VerifyFlush(5);});
    host.GetGpuChannel().reply(1)();
    first.join();
    assert(host.verified_deferred_message_id_==5 && !host.IsLost());
  }
  {
    GpuChannelHost host;
    // A suspended app may miss both original deadlines. Neither fence
    // can be treated as verified until a real reply arrives.
    std::thread first([&]{host.VerifyFlush(UINT32_MAX);});
    auto delayed = host.GetGpuChannel().reply(1);
    std::this_thread::sleep_for(430ms);
    {
      AutoLock lock(host.context_lock_);
      assert(!host.IsLost() && !host.listener_->closed && !host.gpu_channel_->disconnected);
      assert(host.verified_deferred_message_id_==0);
    }
    delayed();
    first.join();
    assert(host.verified_deferred_message_id_==5);
    host.GetGpuChannel().reply(0)();
    host.VerifyFlush(UINT32_MAX);
    assert(host.gpu_channel_->callbacks.size()==2);
    // New work on the same connection must still flush after recovery.
    host.flushed_deferred_message_id_=6;
    std::thread next([&]{host.VerifyFlush(UINT32_MAX);});
    host.GetGpuChannel().reply(2)();
    next.join();
    assert(host.verified_deferred_message_id_==6 && !host.IsLost());
  }
  {
    GpuChannelHost host;
    std::thread first([&]{host.VerifyFlush(5);});
    host.GetGpuChannel().reply(1);
    host.connection_tracker_->OnDisconnectedFromGpuProcess();
    first.join();
    assert(host.IsLost() && !host.verified_deferred_message_id_);
    host.GetGpuChannel().reply(0)();
  }
  {
    GpuChannelHost host;
    std::thread first([&]{host.VerifyFlush(5);});
    host.GetGpuChannel().reply(0);
    {
      AutoLock lock(host.context_lock_);
      host.flushed_deferred_message_id_=9;
    }
    std::thread second([&]{host.VerifyFlush(9);});
    host.GetGpuChannel().reply(1)();
    second.join();
    first.join();
    assert(host.verified_deferred_message_id_==9 && !host.IsLost());
  }
  {
    GpuChannelHost host;
    host.io_thread_->reject=true;
    host.VerifyFlush(5);
    assert(host.IsLost() && !host.verified_deferred_message_id_);
  }
  {
    GpuChannelHost host;
    host.io_thread_->on_io=true;
    host.VerifyFlush(5);
    assert(host.gpu_channel_->sync==1 && host.verified_deferred_message_id_==5);
  }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'flush'
    subprocess.run(['c++','-std=c++17','-pthread','-x','c++','-','-o',exe],input=fixture,text=True,check=True)
    subprocess.run([exe],check=True,timeout=5)
print('Passed concurrent GPU waits, reversed and dropped replies, late replies, resumed rendering, actual disconnect, stopped IO and same-thread dispatch')
