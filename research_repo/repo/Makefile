CC=gcc
all: bench
kernels.o: src/kernels.c
	$(CC) -O1 -fno-tree-vectorize -fno-if-conversion -fno-if-conversion2 -c src/kernels.c -o kernels.o
kernels_vec.o: src/kernels_vec.c
	$(CC) -O3 -c src/kernels_vec.c -o kernels_vec.o
bench: src/bench.c kernels.o kernels_vec.o
	$(CC) -O2 src/bench.c kernels.o kernels_vec.o -o bench
clean:
	rm -f *.o bench
