# The original MasterCount callback receives ids, count, connection, and task.
# Assemble at the address of the executable extension, followed by SHA256_ASM
# from revival_offline_sha256.py and the ID, expected hash, and constant arrays.
# Set GOT_DELTA relative to position and the *_DISP names relative to the GOT.
# A cache mismatch or API error leaves the original request and dialog intact.
# Master 27 is an embedded dynamic tutorial-contest table and remains requested.

push ebp
    mov ebp, esp
    push ebx
    push esi
    push edi
    and esp, -16
    sub esp, 0x60
    call position
position:
    pop ebx
    add ebx, GOT_DELTA

    cmp word ptr [ebp+0xc], 24
    jne native_callback
    mov eax, dword ptr [ebp+0x10]
    test eax, eax
    jz native_callback
    cmp word ptr [eax+0xb0], 0
    jne native_callback
    mov eax, dword ptr [ebp+0x14]
    test eax, eax
    jz native_callback
    mov esi, dword ptr [ebp+8]
    test esi, esi
    jz native_callback
    lea edi, [ebx+IDS_DISP]
    mov ecx, 24
    cld
    repe cmpsw
    jne native_callback

    call 0x63440
    cmp byte ptr [eax+8], 0
    je native_callback
    lea edi, [ebx+RECORDS_DISP]
    mov esi, 23
check_table:
    movzx eax, word ptr [edi]
    mov dword ptr [esp], eax
    call 0x6a4e0
    test eax, eax
    jz native_callback
    mov edx, dword ptr [edi+4]
    cmp dword ptr [eax+0x2c], edx
    jne native_callback
    mov eax, dword ptr [eax+0x28]
    test eax, eax
    jz native_callback
    mov dword ptr [esp], eax
    mov dword ptr [esp+4], edx
    lea eax, [esp+0x10]
    mov dword ptr [esp+8], eax
    call sha256_hex
    lea eax, [esp+0x10]
    mov dword ptr [esp], eax
    lea eax, [edi+8]
    mov dword ptr [esp+4], eax
    mov dword ptr [esp+8], 64
    call 0x63510
    test eax, eax
    jne native_callback
    add edi, 72
    dec esi
    jnz check_table

    lea eax, [ebx+DYNAMIC_DISP]
    mov dword ptr [ebp+8], eax
    mov dword ptr [ebp+0xc], 1
    mov eax, dword ptr [ebp+0x14]
    mov byte ptr [eax+0x8e], 1

native_callback:
    lea esp, [ebp-12]
    pop edi
    pop esi
    pop ebx
    pop ebp
    push ebp
    mov ebp, esp
    push ebx
    push edi
    jmp 0xdce55
