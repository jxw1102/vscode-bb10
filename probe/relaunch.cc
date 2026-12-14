#include <assert.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

#include "build/build_config.h"
#include "shell/browser/relauncher_qnx.h"

#if BUILDFLAG(IS_QNX)
#include <limits.h>
#include <spawn.h>
#endif

namespace {

pid_t LaunchProbeHelper(int browser_socket, int helper_socket) {
#if BUILDFLAG(IS_QNX)
  (void)browser_socket;
  char executable[PATH_MAX];
  const int file = open("/proc/self/exefile", O_RDONLY);
  assert(file >= 0);
  const ssize_t len = HANDLE_EINTR(read(file, executable, sizeof(executable) - 1));
  close(file);
  assert(len > 0 && static_cast<size_t>(len) < sizeof(executable) - 1);
  executable[len] = '\0';
  executable[strcspn(executable, "\r\n")] = '\0';
  char wait[] = "--wait";
  char* args[] = {executable, wait, nullptr};
  const int fds[] = {SPAWN_FDCLOSED, STDOUT_FILENO, STDERR_FILENO, helper_socket};
  const struct inheritance inherit = {};
  return spawn(executable, 4, fds, &inherit, args, nullptr);
#else
  const pid_t helper = fork();
  if (helper == 0) {
    close(browser_socket);
    _exit(relauncher::internal::QnxWaitForRelaunch(helper_socket) ? 0 : 1);
  }
  return helper;
#endif
}

void CheckHandshake(bool commit) {
  int sockets[2];
  assert(socketpair(AF_UNIX, SOCK_STREAM, 0, sockets) == 0);
  assert(fcntl(sockets[0], F_SETFD, FD_CLOEXEC) == 0);
  assert(fcntl(sockets[1], F_SETFD, FD_CLOEXEC) == 0);
  const pid_t helper = LaunchProbeHelper(sockets[0], sockets[1]);
  assert(helper > 0);
  close(sockets[1]);

  if (commit) {
    assert(relauncher::internal::QnxConfirmRelaunch(sockets[0], 2000));
    struct pollfd parent = {sockets[0], POLLIN, 0};
    // A helper that has relaunched too early would close its socket on exit.
    assert(HANDLE_EINTR(poll(&parent, 1, 100)) == 0);
  } else {
    struct pollfd parent = {sockets[0], POLLIN, 0};
    assert(HANDLE_EINTR(poll(&parent, 1, 2000)) == 1);
    char ready = 0;
    assert(HANDLE_EINTR(recv(sockets[0], &ready, 1, 0)) == 1 && ready == 'R');
  }
  close(sockets[0]);

  int status = 0;
  assert(HANDLE_EINTR(waitpid(helper, &status, 0)) == helper);
  assert(WIFEXITED(status) && WEXITSTATUS(status) == (commit ? 0 : 1));
}

void CheckTimeout() {
  int sockets[2];
  assert(socketpair(AF_UNIX, SOCK_STREAM, 0, sockets) == 0);
  assert(!relauncher::internal::QnxConfirmRelaunch(sockets[0], 50));
  close(sockets[0]);
  close(sockets[1]);
}

}  // namespace

int main(int argc, char** argv) {
  if (argc == 2 && strcmp(argv[1], "--wait") == 0)
    return relauncher::internal::QnxWaitForRelaunch(3) ? 0 : 1;
#if defined(BB10_PROBE_LOG)
  const char* home = getenv("HOME");
  if (!home || home[0] != '/' || chdir(home) != 0 ||
      !freopen("bb10-relaunch.log", "w", stdout)) {
    return 1;
  }
#endif
  CheckHandshake(true);
  CheckHandshake(false);
  CheckTimeout();
  puts("BB10_RELAUNCH_HANDSHAKE_OK");
}
