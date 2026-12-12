# Keystone x86 32-bit, origin 0x26a000, ebx is link GOT 0x1da714.
# RelayOnReceiveMemberGetCommonItemComplete originally parsed item_id (+8)
# and item_count (+12) and built the array at esp+0x40. Before the native
# callback, match at most 143 explicit uint32 pairs by ID and write a snapshot.
# PLT fopen 0x6b330, fread 0x6b390, fclose 0x6b3b0, fwrite 0x6b4d0.
# Input path and snapshot path are at +512 and +576, modes at +640/+644.
pushad
lea esi,[esp+0x64]
cmp dword ptr [esi+4],143
jne done
mov esi,[esi+12]
test esi,esi
jz done
sub esp,0x49c
lea eax,[ebx+0x8faec]
mov [esp],eax
lea eax,[ebx+0x8fb6c]
mov [esp+4],eax
call 0x6b330
test eax,eax
jz original
mov edi,eax
lea eax,[esp+0x10]
mov [esp],eax
mov dword ptr [esp+4],1
mov dword ptr [esp+8],1145
mov [esp+12],edi
call 0x6b390
mov edx,eax
mov [esp],edi
mov edi,edx
call 0x6b3b0
cmp edi,1144
jne original
xor edi,edi
nextrow:
mov eax,[esi+edi*4]
test eax,eax
jz release
mov edx,[eax+8]
xor ecx,ecx
find:
cmp [esp+ecx*8+0x10],edx
je found
inc ecx
cmp ecx,143
jb find
jmp remaining
found:
mov edx,[esp+ecx*8+0x14]
cmp edx,999999999
ja remaining
mov [eax+12],edx
remaining:
inc edi
cmp edi,143
jb nextrow
original:
xor edi,edi
collect:
mov eax,[esi+edi*4]
test eax,eax
jz release
mov ecx,[eax+8]
mov edx,[eax+12]
mov [esp+edi*8+0x10],ecx
mov [esp+edi*8+0x14],edx
inc edi
cmp edi,143
jb collect
lea eax,[ebx+0x8fb2c]
mov [esp],eax
lea eax,[ebx+0x8fb70]
mov [esp+4],eax
call 0x6b330
test eax,eax
jz release
mov edi,eax
lea eax,[esp+0x10]
mov [esp],eax
mov dword ptr [esp+4],1
mov dword ptr [esp+8],1144
mov [esp+12],edi
call 0x6b4d0
mov [esp],edi
call 0x6b3b0
release:
add esp,0x49c
done:
popad
mov eax,[ebp+12]
test eax,eax
ret
