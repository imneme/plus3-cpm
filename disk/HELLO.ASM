; HELLO.ASM: a first program for CP/M on the Spectrum +3.
; ASM HELLO, then LOAD HELLO, then HELLO.
	org	100h
bdos	equ	5
print	equ	9
	lxi	d,msg
	mvi	c,print
	call	bdos
	ret
msg:	db	'Hello from CP/M on the Spectrum +3!',13,10,'$'
	end
