#include <limits.h>
#include <stdbool.h>
#include <stdlib.h>

#include "executable-path.h"

static int set_library_path(const char *runtime) {
  const char *inherited = getenv("LD_LIBRARY_PATH");
  if (!inherited || !*inherited)
    return setenv("LD_LIBRARY_PATH", runtime, 1);

  size_t size = strlen(runtime) + strlen(inherited) + 2;
  char *path = malloc(size);
  if (!path)
    return -1;
  snprintf(path, size, "%s:%s", runtime, inherited);
  int status = setenv("LD_LIBRARY_PATH", path, 1);
  int saved_errno = errno;
  free(path);
  errno = saved_errno;
  return status;
}

int main(int argc, char **argv) {
  char runtime[PATH_MAX];
  char electron[PATH_MAX];

  if (read_executable(runtime, sizeof(runtime)) != 0) {
    perror("Resolve node path");
    return EXIT_FAILURE;
  }

  char *name = strrchr(runtime, '/');
  bool code_cli = name && strcmp(name, "/code-oss") == 0;
  const char *askpass_type = NULL;
  if (name) {
    if (strcmp(name, "/git-askpass") == 0)
      askpass_type = "https";
    else if (strcmp(name, "/ssh-askpass") == 0)
      askpass_type = "ssh";
    *name = '\0';
  }
  char *bin = strrchr(runtime, '/');
  if (runtime[0] != '/' || !bin || strcmp(bin, "/bin") != 0) {
    fputs("Expected node in the Electron runtime bin directory.\n", stderr);
    return EXIT_FAILURE;
  }
  *bin = '\0';

  if (join_path(electron, sizeof(electron), runtime, "electron") != 0 ||
      set_library_path(runtime) != 0 ||
      setenv("ELECTRON_RUN_AS_NODE", "1", 1) != 0) {
    perror("Prepare Electron Node mode");
    return EXIT_FAILURE;
  }

  char cli[PATH_MAX];
  char **cli_args = NULL;
  char *askpass_args[4];
  if (code_cli) {
    if (join_path(cli, sizeof(cli), runtime, "resources/app/out/cli.js") != 0) {
      perror("Resolve Code - OSS CLI path");
      return EXIT_FAILURE;
    }
    cli_args = calloc((size_t)argc + 2, sizeof(*cli_args));
    if (!cli_args) {
      perror("Prepare Code - OSS arguments");
      return EXIT_FAILURE;
    }
    cli_args[0] = argv[0];
    cli_args[1] = cli;
    for (int i = 1; i < argc; ++i)
      cli_args[i + 1] = argv[i];
    argv = cli_args;
  } else if (askpass_type) {
    if (argc != 2 || setenv("VSCODE_GIT_ASKPASS_TYPE", askpass_type, 1) != 0)
      return EXIT_FAILURE;
    char *script = getenv("VSCODE_GIT_ASKPASS_MAIN");
    if (!script || !*script)
      return puts("") < 0 ? EXIT_FAILURE : EXIT_SUCCESS;

    askpass_args[0] = argv[0];
    askpass_args[1] = script;
    askpass_args[2] = argv[1];
    askpass_args[3] = NULL;
    argv = askpass_args;
  }
  execv(electron, argv);
  perror("Start Electron Node mode");
  free(cli_args);
  return EXIT_FAILURE;
}
