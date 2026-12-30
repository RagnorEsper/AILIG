/* SHA-256 for canonical CIR descriptors. Input is bounded by CIR_LIMIT. */
#ifdef AILIG_NATIVE_TEMP
#include "storage_abi.h"
extern uint64_t ailig_module_sharound(uint64_t,uint64_t,uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_module_shaschedule(uint64_t,uint64_t);
extern uint64_t ailig_module_shafeed(uint64_t,uint64_t);
extern uint64_t ailig_module_shapermute(uint64_t,uint64_t,uint64_t);

/* Reference packing used by the independent test vectors. */
static inline uint64_t sha_pair(uint32_t lo,uint32_t hi) {
    return lo | ((uint64_t)hi<<32);
}

#include "runtime_abi.h"
extern uint64_t ailig_graph_main(uint64_t,uint64_t,uint64_t,uint64_t);

static uint64_t sha_plan_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    switch (action) {
    case 399: return ailig_module_shaschedule(a,b);
    case 431: return ailig_module_shafeed(a,b);
    case 900: return ailig_module_shapermute(a,c,b);
    case 335: case 407: case 415: case 439: case 455: case 463:
        return ailig_module_main(action,a,b);
    default: return ailig_graph_main(action,a,b,c);
    }
}

/* No allocation is requested by this plan. The provider is present solely
   because V4 requires one; all working regions are fixed stack grants. */
static void *sha_no_resize(void *p,size_t o,size_t n) {
    (void)p;(void)o;(void)n;return NULL;
}

static struct ailig_native_result_v1 sha_plan_run(const char *data,size_t first,
        const char *tail,size_t second,uint64_t *words,size_t count,
        char *out,size_t extent,uint64_t fuel) {
    const struct ailig_word_region_v1 grants[]={{data,first,1,0},{tail,second,1,0},
        {words,count,8,1},{out,extent,1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=5,
        .fuel=fuel,.program_action=242,.step=sha_plan_step};
    struct ailig_region_v1 unused={0};
    return ailig_word_machine_v4(&plan,16,sha_no_resize,&unused,4);
}

static void sha256_parts(const char *data,size_t first,const char *tail,size_t second,
                         char out[65]) {
    uint64_t words[100];
    if (first>67108864 || second>67108864-first) __builtin_trap();
    struct ailig_native_result_v1 got=sha_plan_run(data,first,tail,second,
        words,100,out,65,1024+8192*((first+second)/64+2));
    if (got.status || got.value!=1) __builtin_trap();
}

#else
/* SHA-256 for the canonical CIR descriptors. Input is bounded by CIR_LIMIT. */
static uint32_t rotr32(uint32_t x, unsigned n) {
    return (x >> n) | (x << (32 - n));
}


/* Read two consecutive spans without allocating a concatenation buffer. */
static void sha256_parts(const char *data, size_t first, const char *tail, size_t second,
                         char out[65]) {
    size_t size=first+second;
    static const uint32_t k[64] = {
        0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
        0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
        0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
        0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
        0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
        0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
        0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
        0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
    };
    uint32_t h[] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,
                    0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
    size_t total = (size + 72) & ~(size_t)63;
    for (size_t pos = 0; pos < total; pos += 64) {
        uint32_t w[64] = {0};
        for (size_t i = 0; i < 64; ++i) {
            size_t j = pos + i;
            uint32_t byte = j < first ? (unsigned char)data[j] :
                            j < size ? (unsigned char)tail[j-first] : j == size ? 128 : 0;
            if (j >= total - 8) byte = ((uint64_t)size * 8 >> (8 * (total - j - 1))) & 255;
            w[i/4] = (w[i/4] << 8) | byte;
        }
        for (size_t i = 16; i < 64; ++i) {
            uint32_t x = w[i-15], y = w[i-2];
            w[i] = w[i-16] + (rotr32(x,7)^rotr32(x,18)^(x>>3)) +
                   w[i-7] + (rotr32(y,17)^rotr32(y,19)^(y>>10));
        }
        uint32_t a=h[0], b=h[1], c=h[2], d=h[3], e=h[4], f=h[5], g=h[6], z=h[7];
        for (size_t i = 0; i < 64; ++i) {
            uint32_t t = z + (rotr32(e,6)^rotr32(e,11)^rotr32(e,25)) +
                         ((e&f)^(~e&g)) + k[i] + w[i];
            uint32_t u = (rotr32(a,2)^rotr32(a,13)^rotr32(a,22)) + ((a&b)^(a&c)^(b&c));
            z=g; g=f; f=e; e=d+t; d=c; c=b; b=a; a=t+u;
        }
        h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=z;
    }
    for (size_t i = 0; i < 64; ++i)
        out[i] = "0123456789abcdef"[(h[i/8] >> (28-4*(i%8))) & 15];
    out[64] = 0;
}

#endif

static void sha256_hex(const char *data, size_t size, char out[65]) {
    sha256_parts(data,size,NULL,0,out);
}
