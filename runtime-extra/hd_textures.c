// HD texture replacement for Mario Sports Mix.
//
// A pack lives in mods/textures beside the game (or wherever WII_RECOMP_HD_TEXTURES
// points): PNGs named the way Dolphin's texture packs name them,
//   tex1_<width>x<height>[_m]_<hash>[_<palette hash>][_<format>].png
// in any folder under it, so the archive.org RMKE01 pack keeps its own folder layout.
// The hash is XXH64 of the texture's stored level-0 bytes (seed 0), the same hash Dolphin
// writes in its names, so a Dolphin pack matches without renaming. A PNG may be bigger
// than the Wii texture: the draw then uses its size, keeping the picture sharp at 3x or
// 4x. A texture with no matching PNG keeps the game's own pixels.
//
// WII_RECOMP_TEXTURE_LOG=1 prints each replacement once.
#include <dirent.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#include "hd_textures.h"

#define STB_IMAGE_IMPLEMENTATION
#define STBI_ONLY_PNG
#define STBI_NO_STDIO
#define STBI_NO_HDR
#include "stb_image.h"

enum { MAX_FILES = 4096, MAX_DEPTH = 4, MAX_FILE_BYTES = 64 * 1024 * 1024 };

typedef struct {
  char *path;
  uint32_t width, height;
  uint64_t hash;
} PackFile;

static PackFile *files;
static int file_count;
static int scanned;
static int log_on = -1;
static uint8_t *result_rgba;
static size_t result_bytes;

static uint64_t rotl64(uint64_t x, int r) { return (x << r) | (x >> (64 - r)); }

// XXH64, seed 0 (the xxHash specification).
uint64_t hd_texture_hash(const uint8_t *data, uint32_t bytes) {
  const uint64_t P1 = 11400714785074694791ull, P2 = 14029467366897019727ull, P3 = 1609587929392839161ull,
                 P4 = 9650029242287828579ull, P5 = 2870177450012600261ull;
  const uint8_t *p = data, *end = data + bytes;
  uint64_t h;
  if (bytes >= 32) {
    const uint8_t *limit = end - 32;
    uint64_t v1 = P1 + P2, v2 = P2, v3 = 0, v4 = (uint64_t)0 - P1;
    do {
      uint64_t k;
      memcpy(&k, p, 8); v1 = rotl64(v1 + k * P2, 31) * P1; p += 8;
      memcpy(&k, p, 8); v2 = rotl64(v2 + k * P2, 31) * P1; p += 8;
      memcpy(&k, p, 8); v3 = rotl64(v3 + k * P2, 31) * P1; p += 8;
      memcpy(&k, p, 8); v4 = rotl64(v4 + k * P2, 31) * P1; p += 8;
    } while (p <= limit);
    h = rotl64(v1, 1) + rotl64(v2, 7) + rotl64(v3, 12) + rotl64(v4, 18);
    v1 = rotl64(v1 * P2, 31) * P1; h ^= v1; h = h * P1 + P4;
    v2 = rotl64(v2 * P2, 31) * P1; h ^= v2; h = h * P1 + P4;
    v3 = rotl64(v3 * P2, 31) * P1; h ^= v3; h = h * P1 + P4;
    v4 = rotl64(v4 * P2, 31) * P1; h ^= v4; h = h * P1 + P4;
  } else {
    h = P5;
  }
  h += bytes;
  while (p + 8 <= end) {
    uint64_t k;
    memcpy(&k, p, 8);
    k = rotl64(k * P2, 31) * P1;
    h ^= k;
    h = rotl64(h, 27) * P1 + P4;
    p += 8;
  }
  if (p + 4 <= end) {
    uint32_t k;
    memcpy(&k, p, 4);
    h ^= (uint64_t)k * P1;
    h = rotl64(h, 23) * P2 + P3;
    p += 4;
  }
  while (p < end) {
    h ^= (uint64_t)(*p++) * P5;
    h = rotl64(h, 11) * P1;
  }
  h ^= h >> 33;
  h *= P2;
  h ^= h >> 29;
  h *= P3;
  h ^= h >> 32;
  return h;
}

// Level-0 stored bytes, the same span image_bytes() in gx_texture.c works out.
static uint32_t level0_bytes(int format, uint32_t width, uint32_t height) {
  static const uint8_t bits[16] = {4, 8, 8, 16, 16, 16, 32, 0, 4, 8, 16, 0, 0, 0, 4, 0};
  if (format < 0 || format > 15 || !bits[format]) return 0;
  uint32_t tile_width = bits[format] <= 8 ? 8 : 4, tile_height = bits[format] == 4 ? 8 : 4;
  uint32_t aligned_w = (width + tile_width - 1) & ~(tile_width - 1);
  uint32_t aligned_h = (height + tile_height - 1) & ~(tile_height - 1);
  return aligned_w * aligned_h * bits[format] / 8;
}

static int lower(int c) { return c >= 'A' && c <= 'Z' ? c + 32 : c; }

static int ends_with_png(const char *name) {
  size_t length = strlen(name);
  static const char ext[] = ".png";
  if (length <= 4) return 0;
  for (int i = 0; i < 4; i++) {
    if (lower((unsigned char)name[length - 4 + i]) != ext[i]) return 0;
  }
  return 1;
}

static int hex_value(int c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

// tex1_<w>x<h>[_m]_<16 hex digits>... (or plain <w>x<h>_<hash>.png).
static int parse_name(const char *name, uint32_t *out_w, uint32_t *out_h, uint64_t *out_hash) {
  const char *base = name;
  for (const char *at = name; *at; at++) {
    if (lower((unsigned char)at[0]) == 't' && lower((unsigned char)at[1]) == 'e' && lower((unsigned char)at[2]) == 'x' &&
        at[3] == '1' && at[4] == '_') {
      base = at + 5;
      break;
    }
  }
  for (const char *q = base; *q; q++) {
    if (*q < '0' || *q > '9') continue;
    if (q != base && q[-1] >= '0' && q[-1] <= '9') continue;
    char *end;
    unsigned long w = strtoul(q, &end, 10);
    if (*end != 'x' && *end != 'X') continue;
    char *end2;
    unsigned long h = strtoul(end + 1, &end2, 10);
    if (end2 == end + 1 || w == 0 || h == 0 || w > 8192 || h > 8192) continue;
    const char *r = end2;
    if (r[0] == '_' && (r[1] == 'm' || r[1] == 'M') && r[2] == '_') r += 2;
    if (*r != '_') continue;
    r++;
    uint64_t hash = 0;
    int digits = 0;
    while (digits < 16) {
      int d = hex_value((unsigned char)*r);
      if (d < 0) break;
      hash = (hash << 4) | (uint64_t)d;
      r++;
      digits++;
    }
    if (digits != 16) continue;
    *out_w = (uint32_t)w;
    *out_h = (uint32_t)h;
    *out_hash = hash;
    return 1;
  }
  return 0;
}

static int is_folder(const char *path) {
  struct stat info;
  return !stat(path, &info) && S_ISDIR(info.st_mode);
}

static char *join(const char *folder, const char *name) {
  size_t length = strlen(folder) + 1 + strlen(name) + 1;
  char *path = malloc(length);
  if (path) snprintf(path, length, "%s/%s", folder, name);
  return path;
}

static void scan_folder(const char *folder, int depth) {
  if (depth > MAX_DEPTH || file_count >= MAX_FILES) return;
  DIR *dir = opendir(folder);
  if (!dir) return;
  struct dirent *entry;
  while ((entry = readdir(dir)) && file_count < MAX_FILES) {
    if (!strcmp(entry->d_name, ".") || !strcmp(entry->d_name, "..")) continue;
    char *path = join(folder, entry->d_name);
    if (!path) break;
    if (is_folder(path)) {
      scan_folder(path, depth + 1);
    } else if (ends_with_png(entry->d_name)) {
      uint32_t w, h;
      uint64_t hash;
      if (parse_name(entry->d_name, &w, &h, &hash)) {
        PackFile *grown = realloc(files, sizeof *files * (size_t)(file_count + 1));
        if (!grown) { free(path); break; }
        files = grown;
        files[file_count].path = path;
        files[file_count].width = w;
        files[file_count].height = h;
        files[file_count].hash = hash;
        file_count++;
        continue;
      }
    }
    free(path);
  }
  closedir(dir);
}

static void start_once(void) {
  if (scanned) return;
  scanned = 1;
  const char *folder = getenv("WII_RECOMP_HD_TEXTURES");
  if (!folder || !*folder) folder = "mods/textures";
  scan_folder(folder, 0);
  if (file_count) fprintf(stderr, "textures: %d replacement(s) in %s\n", file_count, folder);
}

HdTexture hd_texture_apply(uint32_t width, uint32_t height, uint32_t levels, int format, uint8_t *rgba,
                           const uint8_t *raw, uint32_t raw_bytes) {
  (void)levels;
  (void)rgba;
  HdTexture none = {0, 0, 0, 0};
  start_once();
  if (!file_count) return none;
  uint32_t span = level0_bytes(format, width, height);
  if (!span || span > raw_bytes) span = raw_bytes;
  uint64_t hash = hd_texture_hash(raw, span);
  for (int i = 0; i < file_count; i++) {
    if (files[i].width != width || files[i].height != height || files[i].hash != hash) continue;
    FILE *file = fopen(files[i].path, "rb");
    if (!file) continue;
    fseek(file, 0, SEEK_END);
    long size = ftell(file);
    rewind(file);
    if (size <= 0 || size > MAX_FILE_BYTES) { fclose(file); continue; }
    uint8_t *data = malloc((size_t)size);
    if (!data) { fclose(file); continue; }
    if (fread(data, 1, (size_t)size, file) != (size_t)size) { free(data); fclose(file); continue; }
    fclose(file);
    int pw = 0, ph = 0, comp = 0;
    stbi_uc *decoded = stbi_load_from_memory(data, (int)size, &pw, &ph, &comp, 4);
    free(data);
    if (!decoded || pw <= 0 || ph <= 0) {
      if (decoded) stbi_image_free(decoded);
      continue;
    }
    size_t needed = (size_t)pw * (size_t)ph * 4;
    uint8_t *grown = realloc(result_rgba, needed);
    if (!grown) { stbi_image_free(decoded); continue; }
    result_rgba = grown;
    result_bytes = needed;
    memcpy(result_rgba, decoded, needed);
    stbi_image_free(decoded);
    if (log_on < 0) log_on = getenv("WII_RECOMP_TEXTURE_LOG") != 0;
    if (log_on) fprintf(stderr, "textures: replaced %ux%u with %s (%dx%d)\n", width, height, files[i].path, pw, ph);
    HdTexture hit = {(uint32_t)pw, (uint32_t)ph, 1, result_rgba};
    return hit;
  }
  return none;
}

// A tiny self-test used by CI (cc -DHD_TEXTURES_TEST runtime-extra/hd_textures.c):
// the standard XXH64 vectors of "abc" and the empty string at seed 0.
#ifdef HD_TEXTURES_TEST
int main(void) {
  printf("%016llx\n", (unsigned long long)hd_texture_hash((const uint8_t *)"abc", 3));
  printf("%016llx\n", (unsigned long long)hd_texture_hash((const uint8_t *)"", 0));
  return 0;
}
#endif
