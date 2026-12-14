#include <errno.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <unistd.h>

#include <algorithm>
#include <vector>

#include "snapshot/qnx/process_reader_qnx.h"

#if defined(BB10_PROBE_CAPTURE)
#include "util/misc/capture_context.h"
#endif

namespace {

constexpr uint32_t kVfpLow = 0x12345678;
constexpr uint32_t kVfpHigh = 0x3ffedcba;
constexpr uint64_t kExpectedVfp =
    (static_cast<uint64_t>(kVfpHigh) << 32) | kVfpLow;

#if defined(BB10_PROBE_CAPTURE)
bool CheckLocalContext() {
  crashpad::NativeCPUContext context{};
  uint32_t sp;
  asm volatile("mov %0, sp\n\tvmov d8, %1, %2"
               : "=&r"(sp)
               : "r"(kVfpLow), "r"(kVfpHigh)
               : "d8");
  crashpad::CaptureContext(&context);
  const uint32_t lr = context.cpu.gpr[ARM_REG_LR];
  return context.cpu.gpr[ARM_REG_SP] == sp && lr != 0 &&
         context.cpu.gpr[ARM_REG_PC] == (lr & ~uint32_t{1}) &&
         ((context.cpu.spsr >> 5) & 1) == (lr & 1) &&
         context.fpu.un.vfp.reg.v3.D[8] == kExpectedVfp;
}
#endif

bool CheckStoppedChild(pid_t child, uintptr_t address) {
  crashpad::ProcessReaderQnx reader;
  if (!reader.Initialize(child) || reader.ProcessInfo().parent != getpid()) {
    fputs("Unable to query the child process.\n", stderr);
    return false;
  }

  std::vector<procfs_mapinfo> maps;
  if (!reader.MemoryMap(&maps) ||
      std::none_of(maps.begin(), maps.end(), [address](const auto& map) {
        return address >= map.vaddr && address - map.vaddr < map.size;
      })) {
    fputs("Unable to locate the child's fixture in its memory map.\n", stderr);
    return false;
  }

  unsigned value = 0;
  if (!reader.ReadMemory(address, sizeof(value), &value) || value != 0x516e7855) {
    fputs("Unable to read the child's fixture.\n", stderr);
    return false;
  }

  std::vector<procfs_status> threads;
  crashpad::CPUContextARM context{};
  if (!reader.Threads(&threads) || threads.size() != 1 ||
      !reader.ReadRegisters(threads.front().tid, &context) ||
      context.pc == 0 || context.sp == 0) {
    fputs("Unable to read the child's ARM thread context.\n", stderr);
    return false;
  }
  if (reader.ThreadName(threads.front().tid) != "bb10-probe") {
    fputs("Unable to read the child's thread name.\n", stderr);
    return false;
  }
  if (!context.have_vfp_regs || context.vfp_regs.vfp[8] != kExpectedVfp) {
    fputs("Unable to read the child's VFP fixture.\n", stderr);
    return false;
  }
  return true;
}

pid_t WaitForChild(pid_t child, int* status, int flags) {
  pid_t result;
  do {
    result = waitpid(child, status, flags);
  } while (result < 0 && errno == EINTR);
  return result;
}

}  // namespace

int main() {
#if defined(BB10_PROBE_LOG)
  const char* home = getenv("HOME");
  if (!home || home[0] != '/' || chdir(home) != 0 ||
      !freopen("bb10-crashpad-reader.log", "w", stdout) ||
      !freopen("bb10-crashpad-reader-errors.log", "w", stderr)) {
    perror("Open Crashpad reader logs");
    return 1;
  }
#endif
#if defined(BB10_PROBE_CAPTURE)
  if (!CheckLocalContext()) {
    fputs("Unable to capture the local ARM context.\n", stderr);
    return 1;
  }
#endif
  unsigned fixture = 0;
  pid_t child = fork();
  if (child < 0) {
    perror("fork");
    return 1;
  }
  if (child == 0) {
    // Keep the child fixture live while it waits for the parent to read it.
    if (pthread_setname_np(pthread_self(), "bb10-probe") != 0)
      _exit(1);
    *static_cast<volatile unsigned*>(&fixture) = 0x516e7855;
    // d8 is callee-saved, so raise() must preserve it while stopping the child.
    asm volatile("vmov d8, %0, %1" : : "r"(kVfpLow), "r"(kVfpHigh) : "d8");
    raise(SIGSTOP);
    _exit(0);
  }

  int status;
  if (WaitForChild(child, &status, WUNTRACED) != child || !WIFSTOPPED(status)) {
    fputs("The probe child did not stop.\n", stderr);
    return 1;
  }
  bool ok = CheckStoppedChild(child, reinterpret_cast<uintptr_t>(&fixture));
  if (kill(child, SIGCONT) != 0) {
    perror("Resume probe child");
    if (kill(child, SIGKILL) == 0)
      WaitForChild(child, nullptr, 0);
    return 1;
  }
  if (WaitForChild(child, &status, 0) != child ||
      !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
    fputs("The probe child did not exit cleanly.\n", stderr);
    return 1;
  }
  if (!ok)
    return 1;

  puts("BB10_CRASHPAD_PROCESS_READER_OK");
  return 0;
}
