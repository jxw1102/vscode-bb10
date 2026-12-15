"""Exercise BB10's Mojo retry methods against a full nonblocking socket."""
from pathlib import Path
import tempfile
import subprocess

source = Path('.work/chromium-build/src/mojo/core/channel_posix.cc').read_text()
methods = source[source.index('void ChannelPosix::WaitForWriteOnIOThread()'):
                 source.index('void ChannelPosix::ShutDownOnIOThread()')]
methods += source[source.index('void ChannelPosix::OnFileCanWriteWithoutBlocking'):
                  source.index('// Attempts to write a message directly')]
fixture = r'''
#include <cassert>
#include <cerrno>
#include <fcntl.h>
#include <functional>
#include <mutex>
#include <sys/socket.h>
#include <unistd.h>
#define BUILDFLAG(x) 1
#define FROM_HERE 0
namespace base {
using AutoLock=std::lock_guard<std::mutex>;
int Milliseconds(int n){return n;}
template<typename F,typename... A> auto BindOnce(F f,A... a){return std::bind(f,a...);}
}
struct Runner {
  std::function<void()> pending;
  bool RunsTasksInCurrentSequence(){return true;}
  void PostTask(int,std::function<void()>){assert(false);}
  void PostDelayedTask(int,std::function<void()> f,int delay){
    assert(delay>0 && !pending);
    pending=f;
  }
  void tick(){assert(pending);auto f=pending;pending=nullptr;f();}
};
struct ChannelPosix {
  bool pending_write_=false,write_watcher_=true,reject_writes_=false;
  std::mutex write_lock_;
  Runner runner;
  Runner* io_task_runner_=&runner;
  struct Socket {int fd; int get(){return fd;} bool is_valid(){return fd>=0;}} socket_;
  enum class Error { kDisconnected };
  void OnWriteError(Error){assert(false);}
  void WaitForWriteOnIOThread();
  void WaitForWriteOnIOThreadNoLock();
  void OnFileCanWriteWithoutBlocking(int);
  int calls=0;
  bool FlushOutgoingMessagesNoLock(){
    ++calls;
    if(write(socket_.fd,"x",1)<0){
      assert(errno==EAGAIN || errno==EWOULDBLOCK);
      WaitForWriteOnIOThreadNoLock();
    }
    return true;
  }
};
''' + methods + r'''
int main(){
  int fd[2];
  assert(socketpair(AF_UNIX,SOCK_STREAM,0,fd)==0);
  for(int s:fd)assert(fcntl(s,F_SETFL,O_NONBLOCK)==0);
  ChannelPosix channel;
  channel.socket_.fd=fd[0];
  char buf[4096]={};
  while(write(fd[0],buf,sizeof(buf))>0){}
  while(write(fd[0],buf,1)>0){}
  channel.WaitForWriteOnIOThread();
  channel.WaitForWriteOnIOThread();
  channel.runner.tick();
  assert(channel.pending_write_ && channel.calls==1);
  while(read(fd[1],buf,sizeof(buf))>0){}
  channel.runner.tick();
  assert(!channel.pending_write_ && !channel.runner.pending && channel.calls==2);
  assert(read(fd[1],buf,sizeof(buf))==1 && buf[0]=='x');
  channel.WaitForWriteOnIOThread();
  channel.write_watcher_=false;
  channel.runner.tick();
  assert(channel.calls==2 && !channel.pending_write_);
  close(fd[0]);
  close(fd[1]);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'write'
    subprocess.run(['c++','-std=c++17','-x','c++','-','-o',exe],input=fixture,text=True,check=True)
    subprocess.run([exe],check=True,timeout=5)
print('Passed full socket, coalesced retries, resumed write and shutdown')
