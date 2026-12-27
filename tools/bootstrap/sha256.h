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

/* A real 258-word allocation satisfies the memory function's declared
   extent. K holds 32 packed pairs, W holds 64 individual words, and H
   holds four packed state pairs. No native C indexing of these arrays. */
enum { SHA_K=0, SHA_W=32, SHA_H=96 };
_Static_assert(SHA_H+4<=AILIG_SLOT_COUNT, "SHA workspace exceeds storage ABI");

static void sha256_parts(const char *data,size_t first,const char *tail,size_t second,
                         char out[65]) {
    size_t size=first+second;
    uint64_t slots[AILIG_SLOT_COUNT];
    for (size_t i=0;i<36;i++) {
        uint64_t word=ailig_module_main(455,i,0);
        ailig_slot_write(slots,i<32?SHA_K+i:SHA_H+i-32,word);
    }
    size_t total=ailig_module_main(439,size,0);
    if (total==UINT64_MAX) __builtin_trap();
    for (size_t pos=0;pos<total;pos+=64) {
        for (size_t i=0;i<16;i++) {
            uint32_t word=0;
            for (size_t k=0;k<4;k++) {
                size_t j=pos+4*i+k;
                uint32_t byte=j<first?ailig_cell8_read((const uint8_t *)data+j,0):
                              j<size?ailig_cell8_read((const uint8_t *)tail+(j-first),0):
                              (uint32_t)ailig_module_main(463,size,j);
                word=(word<<8)|byte;
            }
            ailig_slot_write(slots,SHA_W+i,word);
        }
        for (size_t i=16;i<64;i++) {
            uint64_t first=ailig_module_shapermute(ailig_slot_read(slots,SHA_W+i-15),0,
                                                 ailig_slot_read(slots,SHA_W+i-2));
            uint64_t second=ailig_module_shapermute(ailig_slot_read(slots,SHA_W+i-16),0,
                                                  ailig_slot_read(slots,SHA_W+i-7));
            ailig_slot_write(slots,SHA_W+i,ailig_module_shaschedule(first,second));
        }
        uint64_t ab=ailig_slot_read(slots,SHA_H), cd=ailig_slot_read(slots,SHA_H+1);
        uint64_t ef=ailig_slot_read(slots,SHA_H+2), gz=ailig_slot_read(slots,SHA_H+3);
        for (size_t i=0;i<64;i++) {
            uint64_t kw=ailig_module_shapermute(ailig_slot_read(slots,SHA_K+i/2),i&1,
                                              ailig_slot_read(slots,SHA_W+i));
            uint64_t next=ailig_module_sharound(ab,cd,ef,gz,kw);
            gz=ailig_module_shapermute(ef,1,gz);
            ef=ailig_module_shapermute(next,1,ef);
            cd=ailig_module_shapermute(ab,1,cd);
            ab=ailig_module_shapermute(next,0,ab);
        }
        ailig_slot_write(slots,SHA_H,ailig_module_shafeed(ailig_slot_read(slots,SHA_H),ab));
        ailig_slot_write(slots,SHA_H+1,ailig_module_shafeed(ailig_slot_read(slots,SHA_H+1),cd));
        ailig_slot_write(slots,SHA_H+2,ailig_module_shafeed(ailig_slot_read(slots,SHA_H+2),ef));
        ailig_slot_write(slots,SHA_H+3,ailig_module_shafeed(ailig_slot_read(slots,SHA_H+3),gz));
    }
    for (size_t i=0;i<4;i++) {
        uint64_t pair=ailig_slot_read(slots,SHA_H+i);
        uint64_t low=ailig_module_main(335,(uint32_t)pair,16|(8u<<8));
        uint64_t high=ailig_module_main(335,pair>>32,16|(8u<<8));
        memcpy(out+16*i,&low,8);
        memcpy(out+16*i+8,&high,8);
    }
    out[64]=0;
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
