#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "libavcodec/avcodec.h"
#include "libavformat/avformat.h"

static int decode_frame(const char *path, enum AVMediaType type,
                        enum AVCodecID codec) {
  AVFormatContext *input = NULL;
  AVCodecContext *decoder = NULL;
  AVPacket *packet = NULL;
  AVFrame *frame = NULL;
  const AVCodec *implementation = NULL;
  int decoded = 0;

  if (avformat_open_input(&input, path, NULL, NULL) < 0 ||
      avformat_find_stream_info(input, NULL) < 0)
    goto done;
  const int stream = av_find_best_stream(input, type, -1, -1,
                                         &implementation, 0);
  if (stream < 0 || !implementation || implementation->id != codec)
    goto done;

  decoder = avcodec_alloc_context3(implementation);
  packet = av_packet_alloc();
  frame = av_frame_alloc();
  if (!decoder || !packet || !frame ||
      avcodec_parameters_to_context(decoder, input->streams[stream]->codecpar) < 0 ||
      avcodec_open2(decoder, implementation, NULL) < 0)
    goto done;

  while (av_read_frame(input, packet) >= 0) {
    if (packet->stream_index == stream) {
      if (avcodec_send_packet(decoder, packet) < 0)
        goto done;
      if (avcodec_receive_frame(decoder, frame) == 0)
        break;
    }
    av_packet_unref(packet);
  }
  if (frame->width == 0 && frame->nb_samples == 0 &&
      (avcodec_send_packet(decoder, NULL) < 0 ||
       avcodec_receive_frame(decoder, frame) < 0))
    goto done;

  decoded = type == AVMEDIA_TYPE_VIDEO ? frame->width == 32 && frame->height == 24
                                       : frame->nb_samples > 0;

done:
  if (!decoded)
    fprintf(stderr, "Could not decode codec %d from %s.\n", codec, path);
  av_frame_free(&frame);
  av_packet_free(&packet);
  avcodec_free_context(&decoder);
  avformat_close_input(&input);
  return decoded;
}

int main(int argc, char **argv) {
  if (argc != 1)
    return 1;
  const char *separator = strrchr(argv[0], '/');
  if (!separator)
    return 1;

#if defined(BB10_PROBE_LOG)
  const char *home = getenv("HOME");
  char log[PATH_MAX];
  if (!home || home[0] != '/')
    return 1;
  const int log_size = snprintf(log, sizeof(log), "%s/bb10-ffmpeg.log", home);
  if (log_size < 0 || (size_t)log_size >= sizeof(log) ||
      !freopen(log, "w", stdout) || !freopen(log, "a", stderr))
    return 1;
#endif

  const int dirname = (int)(separator - argv[0]);
  char mp4[PATH_MAX];
  char webm[PATH_MAX];
  const int mp4_size = snprintf(mp4, sizeof(mp4), "%.*s/h264-aac.mp4",
                                dirname, argv[0]);
  const int webm_size = snprintf(webm, sizeof(webm), "%.*s/opus.webm",
                                 dirname, argv[0]);
  if (mp4_size < 0 || (size_t)mp4_size >= sizeof(mp4) ||
      webm_size < 0 || (size_t)webm_size >= sizeof(webm))
    return 1;
  if (!decode_frame(mp4, AVMEDIA_TYPE_VIDEO, AV_CODEC_ID_H264) ||
      !decode_frame(mp4, AVMEDIA_TYPE_AUDIO, AV_CODEC_ID_AAC) ||
      !decode_frame(webm, AVMEDIA_TYPE_AUDIO, AV_CODEC_ID_OPUS))
    return 2;
  puts("BB10_FFMPEG_CODECS_OK");
  return 0;
}
