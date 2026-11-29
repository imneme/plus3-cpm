; layout.inc: where everything is. bios.z80 (the resident BIOS, in page 3), sys6.z80 (the rest of the BIOS, in
; page 6), cons.z80 (the console, in page 7) and boot.z80 are each assembled on their own: these fixed addresses
; are how they find each other.
;   run mode    1FFD = 01h  pages 0 1 2 3: 64K of RAM for CP/M and its programs
;   screen mode 1FFD = 07h  pages 4 7 6 3: page 4 (the card's driver) at 0000h, page 7 (the screen, then the
;                           console) at 4000h, page 6 (the CCP and BDOS's copy, then sys6) at 8000h
;               or   05h  pages 4 5 6 3, once SCREEN 80 has made page 5 the screen's (SCRMODE says which);
;                           a RAM disk lives in the other of pages 5 and 7
; Page 3 is at C000h in both: the CCP, the BDOS, the resident BIOS, its data and the host buffer.
CCP	EQU	0E100h
BDOS	EQU	0E906h			; the BDOS's entry: past its six-byte serial number
BIOS	EQU	0F700h
CPMLEN	EQU	BIOS-CCP		; the CCP and BDOS together: 1600h
HSTBUF	EQU	0FE00h			; one 512-byte sector, to FFFFh
SHADOW	EQU	08000h			; page 6: the bootstrap loads the system tracks here; the CCP and BDOS stay
P6ORG	EQU	0A200h			; sys6, in page 6, past what the bootstrap loaded (8000h-A1FFh)
CONSORG	EQU	5B00h			; cons, in page 7, just past the screen
RUNMAP	EQU	01h
SCRMAP	EQU	07h
IOBYTE	EQU	0003h
CDISK	EQU	0004h
P1FFD	EQU	1FFDh
P7FFD	EQU	7FFDh
FDCMSR	EQU	2FFDh			; the µPD765A's main status register
FDCDAT	EQU	3FFDh			; and its data register
NCARD	EQU	14			; drives C: to P: can be on a card: a driver CARD.COM puts in page 4
D_READ	EQU	0003h			; its entries (in screen mode): BC:DE = the card's sector, the data in
D_WRITE	EQU	0006h			; HSTBUF; A = 0 if it worked

; the resident BIOS's fixed places, past its 18 jump-table entries
E_SETMAP EQU	BIOS+54			; A = RUNMAP or SCRMAP
E_XLOOPR EQU	BIOS+57			; the floppy's data phase, reading into HSTBUF (uncontended page 3)
E_XLOOPW EQU	BIOS+60			; and writing from it
DPH0	EQU	BIOS+63			; drive A:'s DPH, then B:'s, then their DPB
DPH1	EQU	DPH0+16
DPB0	EQU	DPH1+16

; sys6's entries
P6_BOOT	EQU	P6ORG			; the cold boot's work, in screen mode
P6_WBOOT EQU	P6ORG+3			; the warm boot's
P6_SELDSK EQU	P6ORG+6
P6_HOME	EQU	P6ORG+9
P6_RWPREP EQU	P6ORG+12		; READ and WRITE's bookkeeping: HL = the record's place in HSTBUF
P6_WTHRU EQU	P6ORG+15		; a directory write written through
P6_XFLUSH EQU	P6ORG+18		; HSTBUF written out and forgotten
P6_XCOPY EQU	P6ORG+21		; XLEN bytes from HSTBUF to XDEST

; cons's entries
M_PUTCH	EQU	CONSORG			; C = a character
M_CURON	EQU	CONSORG+3
M_CLRSCR EQU	CONSORG+6
M_KSTAT	EQU	CONSORG+9		; A = FFh if a key is waiting
M_KGET	EQU	CONSORG+12		; A = the key, or 0
M_CUROFF EQU	CONSORG+15

; the data, fixed, below the host buffer (zeroed at cold boot); the card drives' pool runs from the resident
; BIOS's end up to DATA
CBASE	EQU	HSTBUF-4*NCARD		; where each card drive starts on the card
CDPH	EQU	CBASE-2*NCARD		; the card drives' DPHs (0: none)
SSTACK	EQU	CDPH			; SCRCALL's stack, 64 bytes
BSTACK	EQU	SSTACK-64		; the boots' stack, 48 bytes
CSV1	EQU	BSTACK-48-16
ALV1	EQU	CSV1-22
CSV0	EQU	ALV1-16
ALV0	EQU	CSV0-22
DIRBUF	EQU	ALV0-128
VARS	EQU	DIRBUF-64
DATA	EQU	VARS
MOTOR	EQU	VARS			; 08h: the motor's bit in 1FFD
COLD	EQU	VARS+1			; set by the cold boot until the CCP's first command is placed
CURMAP	EQU	VARS+2
SAVSP	EQU	VARS+3			; 2
IDLE	EQU	VARS+5			; 2
CURTRK	EQU	VARS+7			; drive A's head, and (next byte) drive B's
CURTRK1	EQU	VARS+8
BPRES	EQU	VARS+9			; drive B: there?
SEEKTO	EQU	VARS+10
XCMD	EQU	VARS+11
RESBUF	EQU	VARS+12			; 8
SEKDSK	EQU	VARS+20
SEKTRK	EQU	VARS+21			; 2
SEKSEC	EQU	VARS+23			; 2
SEKHST	EQU	VARS+25
HSTDSK	EQU	VARS+26
HSTTRK	EQU	VARS+27			; 2
HSTSEC	EQU	VARS+29
HSTACT	EQU	VARS+30
HSTWRT	EQU	VARS+31
UNACNT	EQU	VARS+32
UNADSK	EQU	VARS+33
UNATRK	EQU	VARS+34			; 2
UNASEC	EQU	VARS+36			; 2
ERFLAG	EQU	VARS+38
RSFLAG	EQU	VARS+39
READOP	EQU	VARS+40
WRTYPE	EQU	VARS+41
DMAADR	EQU	VARS+42			; 2
CURSPT	EQU	VARS+44			; 2: the selected drive's records a track
CURBLK	EQU	VARS+46			; and a block
XDEST	EQU	VARS+47			; 2
XLEN	EQU	VARS+49			; 2
NOFDC	EQU	VARS+51			; no floppy controller (IN 2FFDh read FFh): A: is a RAM disk, if one came
SCRMODE	EQU	VARS+52			; screen mode's 1FFD: SCRMAP (07h), or 05h for SCREEN 80's hi-res screen
CONSW	EQU	VARS+53			; the console's columns, once SCREEN.COM has changed it (0: the system's 64)

; a +3-ish machine with no floppy (a +2A): the tape booter puts a RAM-disk handler here in page 6 (ramdisk.z80)
RDORG	EQU	0B800h			; 'R', 'D', then JP INIT (DPB0 made the RAM disk's), JP READ, JP WRITE
