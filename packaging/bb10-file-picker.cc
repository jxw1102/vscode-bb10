#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <bps/bps.h>
#include <bps/navigator.h>
#include <bps/navigator_invoke.h>
#include <QtCore/QBuffer>
#include <QtCore/QByteArray>
#include <QtCore/QDir>
#include <QtCore/QElapsedTimer>
#include <QtCore/QFile>
#include <QtCore/QFileInfo>
#include <QtCore/QStringList>
#include <QtGui/QApplication>
#include <QtGui/QFileDialog>
#include <QtGui/QFileIconProvider>
#include <QtGui/QPixmap>

namespace {

enum PickerFlags {
  kShowHidden = 1 << 0,
  kAllowNewFolder = 1 << 1,
  kSkipOverwriteConfirmation = 1 << 2,
};

int WriteProtocolHandler(bps_event_t* event) {
  const int count = navigator_invoke_event_get_query_result_action_count(event);
  for (int i = 0; i < count; ++i) {
    const auto* action = navigator_invoke_event_get_query_result_action(event, i);
    if (!action)
      continue;
    const char* key = navigator_invoke_query_result_action_get_default_target(action);
    if (!key || !*key)
      continue;
    const int targets = navigator_invoke_query_result_action_get_target_count(action);
    for (int j = 0; j < targets; ++j) {
      const auto* target = navigator_invoke_query_result_action_get_target(action, j);
      const char* candidate = target ? navigator_invoke_query_result_target_get_key(target) : nullptr;
      if (!candidate || strcmp(candidate, key) != 0)
        continue;
      const char* label = navigator_invoke_query_result_target_get_label(target);
      const char* icon = navigator_invoke_query_result_target_get_icon(target);
      if (printf("%s%c%s%c%s%c", key, '\0', label ? label : key, '\0',
                 icon ? icon : "", '\0') < 0) {
        return EXIT_FAILURE;
      }
      return fflush(stdout) == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
    }
  }
  return EXIT_FAILURE;
}

int QueryProtocolHandler(const char* uri) {
  constexpr char kQueryId[] = "electron-protocol-handler";
  if (navigator_request_events(0) != BPS_SUCCESS)
    return EXIT_FAILURE;
  navigator_invoke_query_t* query = nullptr;
  if (navigator_invoke_query_create(&query) != BPS_SUCCESS)
    return EXIT_FAILURE;
  const bool sent =
      navigator_invoke_query_set_id(query, kQueryId) == BPS_SUCCESS &&
      navigator_invoke_query_set_action(query, "bb.action.OPEN") == BPS_SUCCESS &&
      navigator_invoke_query_set_file_uri(query, uri) == BPS_SUCCESS &&
      navigator_invoke_query_set_target_type_mask(
          query, NAVIGATOR_INVOKE_TARGET_TYPE_APPLICATION) == BPS_SUCCESS &&
      navigator_invoke_query_send(query) == BPS_SUCCESS;
  navigator_invoke_query_destroy(query);
  if (!sent)
    return EXIT_FAILURE;

  constexpr int kTimeoutMs = 750;
  QElapsedTimer timer;
  timer.start();
  for (qint64 elapsed = 0; elapsed < kTimeoutMs; elapsed = timer.elapsed()) {
    bps_event_t* event = nullptr;
    if (bps_get_event(&event, kTimeoutMs - static_cast<int>(elapsed)) != BPS_SUCCESS || !event)
      break;
    if (bps_event_get_domain(event) != navigator_get_domain() ||
        bps_event_get_code(event) != NAVIGATOR_INVOKE_QUERY_RESULT) {
      continue;
    }
    const char* id = navigator_event_get_id(event);
    if (id && strcmp(id, kQueryId) == 0)
      return WriteProtocolHandler(event);
  }
  return EXIT_FAILURE;
}

int WriteFileIcon(int argc, char** argv) {
  if (argc != 4)
    return EXIT_FAILURE;

  char* end = nullptr;
  const long size = strtol(argv[3], &end, 10);
  if (*end || size < 1 || size > 256)
    return EXIT_FAILURE;

  const QFileInfo file(QFile::decodeName(argv[2]));
  const QFileIconProvider provider;
  const int pixels = static_cast<int>(size);
  const QPixmap icon = provider.icon(file).pixmap(pixels, pixels);
  QBuffer encoded;
  if (icon.isNull() || !encoded.open(QIODevice::WriteOnly) ||
      !icon.save(&encoded, "PNG")) {
    return EXIT_FAILURE;
  }

  const QByteArray png = encoded.data();
  const size_t length = static_cast<size_t>(png.size());
  if (fwrite(png.constData(), 1, length, stdout) != length)
    return EXIT_FAILURE;
  return fflush(stdout) == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc > 1 && strcmp(argv[1], "protocol-handler") == 0) {
    if (argc != 3 || bps_initialize() != BPS_SUCCESS)
      return EXIT_FAILURE;
    const int result = QueryProtocolHandler(argv[2]);
    bps_shutdown();
    return result;
  }
  const bool icon = argc > 1 && strcmp(argv[1], "icon") == 0;
  if (!icon && argc < 8) {
    fputs("Expected mode, title, path, button, suffix, filter index and flags.\n",
          stderr);
    return EXIT_FAILURE;
  }

  const bool save = strcmp(argv[1], "save") == 0;
  const bool folder = strcmp(argv[1], "folder") == 0;
  const bool multiple = strcmp(argv[1], "open-many") == 0;
  if (!icon && !save && !folder && !multiple && strcmp(argv[1], "open") != 0) {
    fputs("Invalid file picker mode.\n", stderr);
    return EXIT_FAILURE;
  }

  // Keep the program's payload out of Qt's command-line option processing.
  int qt_argc = 1;
  char* qt_argv[] = {argv[0], nullptr};
  QApplication application(qt_argc, qt_argv);
  if (icon)
    return WriteFileIcon(argc, argv);
  QFileDialog dialog;
  dialog.setOption(QFileDialog::DontUseNativeDialog);
  dialog.setAcceptMode(save ? QFileDialog::AcceptSave : QFileDialog::AcceptOpen);
  if (save)
    dialog.setFileMode(QFileDialog::AnyFile);
  else if (folder)
    dialog.setFileMode(QFileDialog::Directory);
  else if (multiple)
    dialog.setFileMode(QFileDialog::ExistingFiles);
  else
    dialog.setFileMode(QFileDialog::ExistingFile);
  dialog.setOption(QFileDialog::ShowDirsOnly, folder);
  dialog.setWindowTitle(QString::fromUtf8(argv[2]));
  dialog.setWindowState(Qt::WindowMaximized);

  if (argv[3][0]) {
    const QFileInfo initial(QFile::decodeName(argv[3]));
    if (initial.isDir()) {
      dialog.setDirectory(initial.absoluteFilePath());
    } else {
      dialog.setDirectory(initial.absolutePath());
      dialog.selectFile(initial.fileName());
    }
  }
  if (argv[4][0])
    dialog.setLabelText(QFileDialog::Accept, QString::fromUtf8(argv[4]));
  if (argv[5][0])
    dialog.setDefaultSuffix(QString::fromUtf8(argv[5]));

  const unsigned long flags = strtoul(argv[7], nullptr, 10);
  dialog.setOption(QFileDialog::ReadOnly, !(flags & kAllowNewFolder));
  dialog.setOption(QFileDialog::DontConfirmOverwrite,
                   save && (flags & kSkipOverwriteConfirmation));
  if (flags & kShowHidden)
    dialog.setFilter(dialog.filter() | QDir::Hidden);

  if (!folder && argc > 8) {
    QStringList filters;
    for (int i = 8; i < argc; ++i)
      filters.append(QString::fromUtf8(argv[i]));
    dialog.setNameFilters(filters);
    const long index = strtol(argv[6], nullptr, 10);
    if (index >= 1 && index <= filters.size())
      dialog.selectNameFilter(filters.at(static_cast<int>(index - 1)));
  }

  if (dialog.exec() != QDialog::Accepted)
    return EXIT_SUCCESS;

  const int filter_index = dialog.nameFilters().indexOf(dialog.selectedNameFilter()) + 1;
  if (printf("%d%c", filter_index, '\0') < 0)
    return EXIT_FAILURE;
  const QStringList paths = dialog.selectedFiles();
  for (int i = 0; i < paths.size(); ++i) {
    const QByteArray path = QFile::encodeName(paths.at(i));
    const size_t size = static_cast<size_t>(path.size()) + 1;
    if (fwrite(path.constData(), 1, size, stdout) != size)
      return EXIT_FAILURE;
  }
  return fflush(stdout) == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
