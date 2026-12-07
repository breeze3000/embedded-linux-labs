/* zlib-demo.c - lab9: exercise a cross-compiled third-party library */
#include <stdio.h>
#include <string.h>
#include <zlib.h>

int main(int argc, char **argv)
{
	const char *msg = (argc > 1) ? argv[1] : "Bootlin embedded Linux lab9: zlib static/shared link test";
	unsigned char comp[512];
	uLongf compLen = sizeof(comp);
	char back[512];
	uLong backLen = sizeof(back);
	uLong crc;
	int ret;

	printf("zlib version  : %s\n", zlibVersion());
	printf("compile flags : 0x%08lx\n", (unsigned long)zlibCompileFlags());
	printf("input (%u B)  : %s\n", (unsigned)strlen(msg), msg);

	ret = compress2(comp, &compLen, (const Bytef *)msg, strlen(msg) + 1, 9);
	if (ret != Z_OK) { printf("compress2 failed: %d\n", ret); return 1; }
	printf("compressed    : %lu B (ratio %.0f%%)\n", (unsigned long)compLen,
	       100.0 * (double)compLen / (double)(strlen(msg) + 1));

	ret = uncompress((Bytef *)back, &backLen, comp, compLen);
	if (ret != Z_OK) { printf("uncompress failed: %d\n", ret); return 1; }
	if (backLen != strlen(msg) + 1 || memcmp(back, msg, backLen) != 0) {
		printf("round-trip MISMATCH\n");
		return 1;
	}
	printf("decompressed  : %lu B, round-trip OK\n", (unsigned long)backLen);

	crc = crc32(0L, Z_NULL, 0);
	crc = crc32(crc, (const Bytef *)msg, strlen(msg));
	printf("crc32         : 0x%08lx\n", (unsigned long)crc);
	return 0;
}
