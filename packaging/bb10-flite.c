#include <math.h>
#include <stdlib.h>

#include "flite.h"

cst_voice *register_cmu_us_kal16(const char *voice_dir);
void unregister_cmu_us_kal16(cst_voice *voice);

static int parse_number(const char *text, double *value) {
  char *end;
  *value = strtod(text, &end);
  return end != text && *end == '\0' && isfinite(*value);
}

static int play(const cst_wave *wave) {
  if (wave->num_channels != 1)
    return EXIT_FAILURE;
  cst_audiodev *device = audio_open(wave->sample_rate, 1, CST_AUDIO_LINEAR16);
  if (!device)
    return EXIT_FAILURE;

  int index = 0;
  while (index < wave->num_samples) {
    int samples = wave->num_samples - index;
    if (samples > 2048)
      samples = 2048;
    int written = audio_write(device, &wave->samples[index],
                              samples * (int)sizeof(short));
    if (written <= 0 || written % (int)sizeof(short) != 0)
      break;
    index += written / (int)sizeof(short);
  }
  int status = audio_close(device);
  return index == wave->num_samples && status >= 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}

int main(int argc, char **argv) {
  double rate, pitch, volume;
  if (argc != 5 || !parse_number(argv[1], &rate) || rate < 0.1 || rate > 10 ||
      !parse_number(argv[2], &pitch) || pitch < 0 || pitch > 2 ||
      !parse_number(argv[3], &volume) || volume < 0 || volume > 1) {
    return EXIT_FAILURE;
  }

  flite_init();
  cst_voice *voice = register_cmu_us_kal16(NULL);
  if (!voice)
    return EXIT_FAILURE;
  feat_set_float(voice->features, "duration_stretch", (float)(1.1 / rate));
  feat_set_float(voice->features, "int_f0_target_mean",
                 (float)(95.0 * (0.5 + 0.5 * pitch)));
  cst_wave *wave = flite_text_to_wave(argv[4], voice);
  int result = EXIT_FAILURE;
  if (wave) {
    cst_wave_rescale(wave, (int)(volume * 65536.0));
    result = wave->num_samples ? play(wave) : EXIT_SUCCESS;
    delete_wave(wave);
  }
  unregister_cmu_us_kal16(voice);
  return result;
}
