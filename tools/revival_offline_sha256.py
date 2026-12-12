"""Portable i386 SHA-256 used to verify app-private localization input."""
import struct

ROUND_CONSTANTS = (
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
)
INITIAL_STATE = (
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
)
TABLES = struct.pack("<72I", *(ROUND_CONSTANTS + INITIAL_STATE)) + b"0123456789abcdef"

# ESP-relative frame: 256-byte message schedule, 32-byte running state,
# 32-byte working state, then buffered-input cursor, unconsumed size and padding state.
# No calls, TLS, kernel services, vector extensions, or embedded Java hash compatibility layer.
SHA256_ASM = """
sha256_hex:
    push ebp
    mov ebp, esp
    push ebx
    push esi
    push edi
    sub esp, 0x14c
    lea ebx, [ebx+SHA_CONST_DISP]
    lea esi, [ebx+256]
    lea edi, [esp+0x100]
    mov ecx, 8
    cld
    .byte 0xf3, 0xa5
    mov eax, dword ptr [ebp+8]
    mov dword ptr [esp+0x140], eax
    mov eax, dword ptr [ebp+0xc]
    mov dword ptr [esp+0x144], eax
    and dword ptr [esp+0x148], 0

sha_block:
    cmp dword ptr [esp+0x144], 64
    jb sha_pad
    mov esi, dword ptr [esp+0x140]
    add dword ptr [esp+0x140], 64
    sub dword ptr [esp+0x144], 64
    jmp sha_words

sha_pad:
    mov edi, esp
    xor eax, eax
    mov ecx, 16
    rep stosd
    cmp dword ptr [esp+0x148], 1
    je sha_pad_length
    mov esi, dword ptr [esp+0x140]
    mov ecx, dword ptr [esp+0x144]
    mov edx, ecx
    mov edi, esp
    rep movsb
    mov byte ptr [edi], 0x80
    cmp edx, 56
    jb sha_pad_length
    mov dword ptr [esp+0x148], 1
    jmp sha_pad_convert

sha_pad_length:
    mov eax, dword ptr [ebp+0xc]
    shl eax, 3
    bswap eax
    mov dword ptr [esp+60], eax
    mov dword ptr [esp+0x148], 2

sha_pad_convert:
    mov esi, esp

sha_words:
    xor ecx, ecx
sha_big_endian:
    mov eax, dword ptr [esi+ecx*4]
    bswap eax
    mov dword ptr [esp+ecx*4], eax
    inc ecx
    cmp ecx, 16
    jb sha_big_endian

sha_extend:
    mov edi, dword ptr [esp+ecx*4-60]
    mov eax, edi
    mov edx, edi
    ror eax, 7
    ror edx, 18
    shr edi, 3
    xor eax, edx
    xor edi, eax
    add edi, dword ptr [esp+ecx*4-64]
    add edi, dword ptr [esp+ecx*4-28]
    mov esi, dword ptr [esp+ecx*4-8]
    mov eax, esi
    mov edx, esi
    ror eax, 17
    ror edx, 19
    shr esi, 10
    xor eax, edx
    xor eax, esi
    add eax, edi
    mov dword ptr [esp+ecx*4], eax
    inc ecx
    cmp ecx, 64
    jb sha_extend

    lea esi, [esp+0x100]
    lea edi, [esp+0x120]
    mov ecx, 8
    .byte 0xf3, 0xa5
    xor ecx, ecx

sha_round:
    mov edi, dword ptr [esp+0x130]
    mov eax, edi
    mov edx, edi
    mov esi, edi
    ror eax, 6
    ror edx, 11
    ror esi, 25
    xor esi, eax
    xor esi, edx
    mov edx, dword ptr [esp+0x138]
    mov eax, dword ptr [esp+0x134]
    xor eax, edx
    and eax, edi
    xor eax, edx
    add esi, eax
    add esi, dword ptr [esp+0x13c]
    add esi, dword ptr [esp+ecx*4]
    add esi, dword ptr [ebx+ecx*4]

    mov edi, dword ptr [esp+0x120]
    mov eax, edi
    mov edx, edi
    ror eax, 2
    ror edx, 13
    xor eax, edx
    mov edx, edi
    ror edx, 22
    xor eax, edx
    mov edx, dword ptr [esp+0x124]
    mov edi, edx
    and edx, dword ptr [esp+0x120]
    xor edi, dword ptr [esp+0x120]
    and edi, dword ptr [esp+0x128]
    xor edi, edx
    add edi, eax
    add edi, esi

    mov eax, dword ptr [esp+0x138]
    mov dword ptr [esp+0x13c], eax
    mov eax, dword ptr [esp+0x134]
    mov dword ptr [esp+0x138], eax
    mov eax, dword ptr [esp+0x130]
    mov dword ptr [esp+0x134], eax
    add esi, dword ptr [esp+0x12c]
    mov dword ptr [esp+0x130], esi
    mov eax, dword ptr [esp+0x128]
    mov dword ptr [esp+0x12c], eax
    mov eax, dword ptr [esp+0x124]
    mov dword ptr [esp+0x128], eax
    mov eax, dword ptr [esp+0x120]
    mov dword ptr [esp+0x124], eax
    mov dword ptr [esp+0x120], edi
    inc ecx
    cmp ecx, 64
    jb sha_round

    xor ecx, ecx
sha_add:
    mov eax, dword ptr [esp+ecx*4+0x120]
    add dword ptr [esp+ecx*4+0x100], eax
    inc ecx
    cmp ecx, 8
    jb sha_add
    cmp dword ptr [esp+0x148], 2
    jne sha_block

    xor ecx, ecx
    mov edi, dword ptr [ebp+0x10]
sha_hex_word:
    mov esi, dword ptr [esp+0x100+ecx*4]
    mov edx, 8
sha_hex_digit:
    rol esi, 4
    mov eax, esi
    and eax, 15
    mov al, byte ptr [ebx+eax+288]
    stosb
    dec edx
    jne sha_hex_digit
    inc ecx
    cmp ecx, 8
    jb sha_hex_word
    xor eax, eax
    stosb
    lea esp, [ebp-12]
    pop edi
    pop esi
    pop ebx
    pop ebp
    ret
"""


