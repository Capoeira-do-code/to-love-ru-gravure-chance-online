# x86 32-bit, origin 0x26a300. This is only installed over the pinned v014
# Offline response. The extra 0x440 bytes belong to this particular reply.
# Each count corresponds to one row of the verified embedded wardrobe.
jmp near_load
# Entry + 2. Replace the single append in the native loop. EDI is the
# ordinal and ESI is the temporary record. The original append copies it.
cmp dword ptr [esp+0x14],1072
jne original
cmp edi,1072
jae original
cmp byte ptr [esp+0x4bf+4],1
jne original
movzx eax,byte ptr [esp+edi+0x84]
test eax,eax
jz skip
cmp eax,1
je original
pushad
sub esp,28
mov [esp+8],eax
mov eax,[esp+64]
mov [esp],eax
mov [esp+4],esi
mov eax,[esi+8]
mov [esp+12],eax
imul edi,edi,100
add edi,1000000000
again:
call 0x668b0
inc edi
mov [esi+8],edi
dec dword ptr [esp+8]
jnz again
mov eax,[esp+12]
mov [esi+8],eax
add esp,28
popad
skip:
ret
original:
jmp 0x668b0
near_load:
pushad
sub esp,28
mov byte ptr [esp+0x4bf+64],0
lea eax,[ebx+0x8fb74]
mov [esp],eax
lea eax,[ebx+0x8fb6c]
mov [esp+4],eax
call 0x6b330
test eax,eax
jz done
mov edi,eax
lea esi,[esp+0xc0]
mov [esp],esi
mov dword ptr [esp+4],1
mov dword ptr [esp+8],1073
mov [esp+12],edi
call 0x6b390
mov [esp],edi
mov edi,eax
call 0x6b3b0
cmp edi,1072
jne done
xor ecx,ecx
xor edx,edx
verify:
movzx eax,byte ptr [esi+ecx]
cmp ecx,11
jae typecheck
test eax,eax
jz done
typecheck:
test ecx,ecx
jz outfit
cmp ecx,4
jb unique
cmp ecx,931
jb outfit
unique:
cmp eax,1
ja done
jmp advance
outfit:
cmp eax,99
ja done
add edx,eax
cmp edx,1000
ja done
advance:
inc ecx
cmp ecx,1072
jb verify
mov byte ptr [esp+0x4bf+64],1
done:
add esp,28
popad
mov eax,[ebx-0xc68]
ret
