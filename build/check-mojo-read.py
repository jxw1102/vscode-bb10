"""Simulate a lost read notification on a live nonblocking IPC socket."""
from pathlib import Path
import tempfile
import subprocess

source = Path('.work/chromium-build/src/mojo/core/channel_posix.cc').read_text()
start = source.index('void ChannelPosix::CheckPendingRead(')
method = source[start:source.index('\n}',start)+2]
fixture = r'''
#include <cassert>
#include <functional>
#include <cstdio>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <unistd.h>
#define FROM_HERE 0
namespace base {
int Milliseconds(int n){return n;}
template<typename F,typename... A> auto BindOnce(F f,A... a){return std::bind(f,a...);}
}
struct Runner {
  std::function<void()> pending;
  void PostDelayedTask(int,std::function<void()> f,int delay){
    assert(delay>=100 && !pending);
    pending=f;
  }
  void tick(){assert(pending);auto f=pending;pending=nullptr;f();}
};
struct ChannelPosix {
  bool read_watcher_=true, read_since_check_=true, pending_at_last_check_=false;
  Runner runner;
  Runner* io_task_runner_=&runner;
  struct Socket {int fd; int get(){return fd;} bool is_valid(){return fd>=0;}} socket_;
  int reads=0;
  void OnFileCanReadWithoutBlocking(int fd){
    char c;
    assert(recv(fd,&c,1,MSG_DONTWAIT)==1 && c=='a'+reads);
    read_since_check_=true;
    ++reads;
  }
  void CheckPendingRead(int);
};
''' + method + r'''
int main(){
  for(int mode=0;mode<3;++mode){
    int pair[2];assert(!socketpair(AF_UNIX,SOCK_STREAM,0,pair));
    ChannelPosix c;
    int fd=c.socket_.fd=pair[0];
    c.CheckPendingRead(fd);
    c.runner.tick();
    assert(c.reads==0);
    assert(write(pair[1],"ab",2)==2);
    c.runner.tick();
    assert(c.reads==0);
    c.OnFileCanReadWithoutBlocking(fd);
    c.runner.tick();
    assert(c.reads==1);
    c.runner.tick();
    assert(c.reads==2);
    assert(write(pair[1],"c",1)==1);
    c.runner.tick();
    if(mode==0)c.socket_.fd=-1;
    if(mode==1)c.socket_.fd=pair[1];
    if(mode==2)c.read_watcher_=false;
    c.runner.tick();
    assert(!c.runner.pending && c.reads==2);
    close(fd);close(pair[1]);
  }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'read'
    subprocess.run(['c++','-std=c++17','-x','c++','-','-o',exe],input=fixture,text=True,check=True)
    subprocess.run([exe],check=True,timeout=5)
print('Passed idle, normal and missed read notifications, closing and replacement')
