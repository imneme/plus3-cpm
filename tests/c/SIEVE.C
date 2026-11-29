/* BYTE's Sieve of Eratosthenes (Gilbreath, BYTE, September 1981):
   ten passes over 8190 flags; the answer is 1899 primes. */
#ifndef ZX
#include <stdio.h>
#endif

#define SIZE 8190
#define ITERS 10

char flags[SIZE + 1];

int main(void)
{
    int i, prime, k, count, iter;

    for (iter = 1; iter <= ITERS; iter++) {
        count = 0;
        for (i = 0; i <= SIZE; i++)
            flags[i] = 1;
        for (i = 0; i <= SIZE; i++) {
            if (flags[i]) {
                prime = i + i + 3;
                for (k = i + prime; k <= SIZE; k += prime)
                    flags[k] = 0;
                count++;
            }
        }
    }
#ifdef ZX
    return count;               /* PRINT USR 32768 shows it */
#else
    printf("%d primes\n", count);
    return 0;
#endif
}
