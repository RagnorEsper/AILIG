/* SHA-256 for the canonical CIR descriptors. Input is bounded by CIR_LIMIT. */
#ifdef AILIG_NATIVE_TEMP
extern uint64_t ailig_module_sharound(uint64_t,uint64_t,uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_module_shaschedule(uint64_t,uint64_t);
extern uint64_t ailig_module_shafeed(uint64_t,uint64_t);

static uint64_t sha_pair(uint32_t lo,uint32_t hi) {
    return lo | ((uint64_t)hi<<32);
}
#else
static uint32_t rotr32(uint32_t x, unsigned n) {
    return (x >> n) | (x << (32 - n));
}

#endif

/* Read two consecutive spans without allocating a concatenation buffer. */
static void sha256_parts(const char *data, size_t first, const char *tail, size_t second,
                         char out[65]) {
    size_t size=first+second;
#ifdef AILIG_NATIVE_TEMP
    uint32_t k[64], h[8];
    for (size_t i=0;i<36;i++) {
        uint64_t word=ailig_module_main(455,i,0);
        uint32_t *dst=i<32?k+i*2:h+(i-32)*2;
        dst[0]=(uint32_t)word;
        dst[1]=word>>32;
    }
#else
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
#endif
#ifdef AILIG_NATIVE_TEMP
    size_t total=ailig_module_main(439,size,0);
    if (total==UINT64_MAX) __builtin_trap(); /* internal CIR bound */
#else
    size_t total = (size + 72) & ~(size_t)63;
#endif
    for (size_t pos = 0; pos < total; pos += 64) {
        uint32_t w[64] = {0};
        for (size_t i = 0; i < 64; ++i) {
            size_t j = pos + i;
#ifdef AILIG_NATIVE_TEMP
            uint32_t byte=j<first?(unsigned char)data[j]:
                          j<size?(unsigned char)tail[j-first]:
                          (uint32_t)ailig_module_main(463,size,j);
#else
            uint32_t byte = j < first ? (unsigned char)data[j] :
                            j < size ? (unsigned char)tail[j-first] : j == size ? 128 : 0;
            if (j >= total - 8) byte = ((uint64_t)size * 8 >> (8 * (total - j - 1))) & 255;
#endif
            w[i/4] = (w[i/4] << 8) | byte;
        }
        for (size_t i = 16; i < 64; ++i) {
#ifdef AILIG_NATIVE_TEMP
            w[i]=(uint32_t)ailig_module_shaschedule(sha_pair(w[i-15],w[i-2]),
                                             sha_pair(w[i-16],w[i-7]));
#else
            uint32_t x = w[i-15], y = w[i-2];
            w[i] = w[i-16] + (rotr32(x,7)^rotr32(x,18)^(x>>3)) +
                   w[i-7] + (rotr32(y,17)^rotr32(y,19)^(y>>10));
#endif
        }
        uint32_t a=h[0], b=h[1], c=h[2], d=h[3], e=h[4], f=h[5], g=h[6], z=h[7];
        for (size_t i = 0; i < 64; ++i) {
#ifdef AILIG_NATIVE_TEMP
            uint64_t next=ailig_module_sharound(sha_pair(a,b),sha_pair(c,d),
                                                sha_pair(e,f),sha_pair(g,z),sha_pair(k[i],w[i]));
            z=g; g=f; f=e; e=next>>32; d=c; c=b; b=a; a=(uint32_t)next;
#else
            uint32_t t = z + (rotr32(e,6)^rotr32(e,11)^rotr32(e,25)) +
                         ((e&f)^(~e&g)) + k[i] + w[i];
            uint32_t u = (rotr32(a,2)^rotr32(a,13)^rotr32(a,22)) + ((a&b)^(a&c)^(b&c));
            z=g; g=f; f=e; e=d+t; d=c; c=b; b=a; a=t+u;
#endif
        }
#ifdef AILIG_NATIVE_TEMP
        const uint32_t state[]={a,b,c,d,e,f,g,z};
        for (size_t i=0;i<8;i+=2) {
            uint64_t sum=ailig_module_shafeed(sha_pair(h[i],h[i+1]),sha_pair(state[i],state[i+1]));
            h[i]=(uint32_t)sum; h[i+1]=sum>>32;
        }
#else
        h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=z;
#endif
    }
#ifdef AILIG_NATIVE_TEMP
    /* The eight fixed-width hexadecimal words use the reader's formatter. */
    for (size_t i=0;i<8;i++) {
        uint64_t word=ailig_module_main(335,h[i],16|(8u<<8));
        memcpy(out+8*i,&word,8);
    }
#else
    for (size_t i = 0; i < 64; ++i)
        out[i] = "0123456789abcdef"[(h[i/8] >> (28-4*(i%8))) & 15];
#endif
    out[64] = 0;
}

static void sha256_hex(const char *data, size_t size, char out[65]) {
    sha256_parts(data,size,NULL,0,out);
}
