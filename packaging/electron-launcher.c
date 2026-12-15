#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#include "executable-path.h"

static int prepare_temporary_directory(const char *home, char *path, size_t size) {
  if (join_path(path, size, home, "tmp") != 0 ||
      (mkdir(path, 0700) != 0 && errno != EEXIST))
    return -1;
  struct stat info;
  if (stat(path, &info) != 0)
    return -1;
  if (!S_ISDIR(info.st_mode)) {
    errno = ENOTDIR;
    return -1;
  }
  return access(path, W_OK | X_OK);
}

static void record_launch_status(const char *directory, const char *stage,
                                 int status) {
  const int saved_errno = errno;
  char path[PATH_MAX];
  if (join_path(path, sizeof(path), directory, "electron-launcher.status") == 0) {
    int fd = open(path, O_WRONLY | O_CREAT | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK,
                  0600);
    if (fd >= 0) {
      struct stat info;
      if (fstat(fd, &info) == 0 && S_ISREG(info.st_mode) && ftruncate(fd, 0) == 0) {
        char message[128];
        int length = snprintf(message, sizeof(message), "%s (%d)\n", stage, status);
        if (length > 0 && (size_t)length < sizeof(message))
          (void)write(fd, message, (size_t)length);
      }
      close(fd);
    }
  }
  errno = saved_errno;
}

static void capture_startup_errors(const char *directory) {
  struct stat stderr_info;
  if (fstat(STDERR_FILENO, &stderr_info) == 0) {
    struct stat null_info;
    if (!S_ISCHR(stderr_info.st_mode) || stat("/dev/null", &null_info) != 0 ||
        stderr_info.st_dev != null_info.st_dev ||
        stderr_info.st_ino != null_info.st_ino ||
        stderr_info.st_rdev != null_info.st_rdev)
      return;
  }

  char path[PATH_MAX];
  if (join_path(path, sizeof(path), directory, "electron-launcher.stderr") != 0)
    return;
  int fd = open(path, O_WRONLY | O_CREAT | O_NOFOLLOW | O_NONBLOCK, 0600);
  if (fd < 0)
    return;

  struct stat info;
  if (fstat(fd, &info) == 0 && S_ISREG(info.st_mode) && ftruncate(fd, 0) == 0) {
    if (fd == STDERR_FILENO)
      return;
    (void)dup2(fd, STDERR_FILENO);
  }
  close(fd);
}

static int prepend_tool_path(const char *runtime) {
  const char *inherited = getenv("PATH");
  if (!inherited || !inherited[0])
    inherited = "/bin:/usr/bin";

  size_t capacity = strlen(runtime) + strlen(inherited) + sizeof("/bin:");
  char *path = malloc(capacity);
  if (path == NULL)
    return -1;
  snprintf(path, capacity, "%s/bin:%s", runtime, inherited);
  int result = setenv("PATH", path, 1);
  int saved_errno = errno;
  free(path);
  errno = saved_errno;
  return result;
}

static int configure_kerberos(const char *runtime, const char *home) {
  char plugins[PATH_MAX];
  if (join_path(plugins, sizeof(plugins), runtime, "krb5/plugins") != 0)
    return -1;
  struct stat status;
  if (stat(plugins, &status) != 0)
    return errno == ENOENT ? 0 : -1;
  if (!S_ISDIR(status.st_mode)) {
    errno = ENOTDIR;
    return -1;
  }
  if (setenv("KRB5_BB10_PLUGIN_BASE_DIR", plugins, 1) != 0)
    return -1;

  if (getenv("KRB5_CONFIG"))
    return 0;
  char config[PATH_MAX + sizeof(":/etc/krb5.conf")];
  int length = snprintf(config, sizeof(config), "%s/krb5.conf:/etc/krb5.conf", home);
  if (length < 0 || (size_t)length >= sizeof(config)) {
    errno = ENAMETOOLONG;
    return -1;
  }
  return setenv("KRB5_CONFIG", config, 0);
}

int main(int argc, char **argv) {
  char launcher[PATH_MAX];
  char native[PATH_MAX];
  char runtime[PATH_MAX];
  char executable[PATH_MAX];
  char temporary[PATH_MAX];
  char home[PATH_MAX];
  (void)argc;

  const char *home_env = getenv("HOME");
  if (home_env == NULL || home_env[0] != '/') {
    fputs("The application sandbox did not provide an absolute HOME path.\n", stderr);
    return EXIT_FAILURE;
  }
  const size_t home_length = strlen(home_env);
  if (home_length >= sizeof(home)) {
    fputs("The application HOME path is too long.\n", stderr);
    return EXIT_FAILURE;
  }
  memcpy(home, home_env, home_length + 1);

  // Electron compares its child executable with the canonical program path.
  if (read_executable(launcher, sizeof(launcher)) != 0 ||
      realpath(launcher, native) == NULL) {
    perror("Resolve launcher path");
    return EXIT_FAILURE;
  }
  char *base = strrchr(native, '/');
  if (base == NULL) {
    fputs("The launcher path is not absolute.\n", stderr);
    return EXIT_FAILURE;
  }
  *base = '\0';

  if (join_path(runtime, sizeof(runtime), native, "runtime") != 0 ||
      join_path(executable, sizeof(executable), runtime, "electron") != 0) {
    perror("Resolve Electron path");
    return EXIT_FAILURE;
  }

  if (chdir(home) != 0 ||
      prepare_temporary_directory(home, temporary, sizeof(temporary)) != 0) {
    perror("Prepare sandbox working directory");
    return EXIT_FAILURE;
  }
  capture_startup_errors(temporary);

  if (setenv("TMPDIR", temporary, 1) != 0 ||
      setenv("CHROME_EXE_PATH", executable, 1) != 0 ||
      setenv("LD_LIBRARY_PATH", runtime, 1) != 0 ||
      prepend_tool_path(runtime) != 0 ||
      configure_kerberos(runtime, home) != 0) {
    record_launch_status(temporary, "Set Electron runtime environment", errno);
    perror("Set Electron runtime environment");
    return EXIT_FAILURE;
  }

#ifdef BB10_CODE_OSS_188_DEVELOPMENT
  char curl_ca[PATH_MAX];
  if (join_path(curl_ca, sizeof(curl_ca), runtime, "share/git-core/cacert.pem") != 0 ||
      setenv("CURL_CA_BUNDLE", curl_ca, 0) != 0) {
    record_launch_status(temporary, "Set curl CA bundle", errno);
    return EXIT_FAILURE;
  }

#endif

#if defined(BB10_CODE_OSS_188_DEVELOPMENT) || defined(BB10_DESKTOP_CONTROLS)
  if (
#if defined(BB10_CODE_OSS_188_DEVELOPMENT) || defined(BB10_OBSIDIAN_INPUT)
      setenv("BB10_CODE_NATIVE_PANEL", "1", 1) != 0 ||
#endif
#ifdef BB10_OBSIDIAN_INPUT
      setenv("BB10_OBSIDIAN_INPUT", "1", 1) != 0 ||
#endif
      setenv("BB10_CODE_INPUT_HEALTH", "1", 1) != 0 ||
      setenv("BB10_CODE_RUNTIME", runtime, 1) != 0 ||
      setenv("BB10_CODE_TOUCH_SCROLL", "1", 1) != 0) {
    record_launch_status(temporary, "Set desktop input environment", errno);
    perror("Set desktop input environment");
    return EXIT_FAILURE;
  }
#endif

#ifdef BB10_PORTRAIT_ONLY
  if (setenv("BB10_PORTRAIT_ONLY", "1", 1) != 0) {
    record_launch_status(temporary, "Set portrait orientation", errno);
    perror("Set portrait orientation");
    return EXIT_FAILURE;
  }
#endif

#if defined(BB10_CODE_OSS_188_DEVELOPMENT) || defined(BB10_ELECTRON28_RUNTIME) || defined(BB10_DESKTOP_CONTROLS)
  // QNX Screen window handles belong to the browser process. BB10 also
  // lacks Chromium's renderer sandbox.
  // Leave V8 tiering at its default in builds without debug assertions.
  const char *switches[] = {
#ifdef BB10_CODE_OSS_188_DEVELOPMENT
    // Keep the BB10 loader and bundled bin paths set above. Running a login
    // shell here can reorder PATH before the debugger and Git resolve tools.
    "--force-disable-user-env",
#endif
#if defined(BB10_CODE_OSS_188_DEVELOPMENT) || defined(BB10_DESKTOP_CONTROLS)
    // On BB10 a hidden canvas can block CrRendererMain in OrderingBarrier
    // while the compositor holds the GPU channel lock across a sync Flush.
    // Avoid the extra aggressive canvas flush, keeping page throttling on.
    "--disable-features=CanvasFreeMemoryWhenHidden",
    "--enable-features=NonBlockingCommit",
    "--num-raster-threads=2",
    // Select QNX Screen's CPU-backed canvas for the workbench. GPU channel
    // fence waits can otherwise stall input indefinitely on the Passport.
    "--disable-gpu",
    "--disable-gpu-compositing",
    "--disable-accelerated-2d-canvas",
#endif
    "--in-process-gpu",
    "--no-sandbox",
#ifdef BB10_BASELINE_JIT_ONLY
    "--js-flags=--max-opt=1",
#endif
  };
  const size_t count = sizeof(switches) / sizeof(switches[0]);
  char **launch = calloc((size_t)argc + count + 1, sizeof(*launch));
  if (!launch)
    return EXIT_FAILURE;
  launch[0] = executable;
  for (size_t i = 0; i < count; ++i)
    launch[i + 1] = (char *)switches[i];
  for (int i = 1; i < argc; ++i)
    launch[i + count] = argv[i];
  argv = launch;
#else
  argv[0] = executable;
#endif
  record_launch_status(temporary, "Hand off to Electron", 0);
  execv(executable, argv);
  record_launch_status(temporary, "Launch Electron", errno);
  perror("Launch Electron");
  return EXIT_FAILURE;
}
