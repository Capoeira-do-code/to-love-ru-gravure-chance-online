# x86 32-bit, GOT 0x42f75c. Sections are assembled at fixed virtual addresses.
# The offline inventory writer and the server refresh path never share a build.
# Section: common 0x449000
# The header + and Gacha Buy shortcut open the desktop Gem Shop.
lea eax,[ebx+0x1a0b4]
jmp 0x449010
# Section: common 0x449010
# Both desktop shops check for a command every eighth frame after opening.
# The offline snapshot preserves EAX (event string) with pushad/popad.
push ebp
mov ebp,esp
and esp,-16
sub esp,16
call 0x449500
mov dword ptr [ebx+0x16794],432000
call 0x449080
leave
ret
# Section: common 0x449040
lea eax,[ebx+0x1a0c4]
jmp 0x449080
# Section: common 0x449060
# Coin Shop opens the desktop item catalog, separate from Gems.
lea eax,[ebx+0x1a16c]
jmp 0x449010
# Section: common 0x449080
# __android_log_vprint(ANDROID_LOG_INFO, "GrvMenu", static event, unused)
push ebp
mov ebp,esp
and esp,-16
sub esp,16
mov dword ptr [esp],4
lea ecx,[ebx+0x1a0a4]
mov [esp+4],ecx
mov [esp+8],eax
mov [esp+12],esp
call 0x9a0d0
leave
ret
# Section: common 0x449100
# MenuHUD::UpdateHeader always gets SaveDataManager back in EAX.
cmp dword ptr [ebx+0x16794],0
je resume
dec dword ptr [ebx+0x16794]
test byte ptr [ebx+0x16794],7
jne resume
pushad
sub esp,0x2c
lea edi,[ebx+0x1a0e4]
lea ecx,[ebx+0x1a164]
mov [esp],edi
mov [esp+4],ecx
call 0x9a170
test eax,eax
jz restore
mov esi,eax
lea eax,[esp+16]
mov [esp],eax
mov dword ptr [esp+4],1
mov dword ptr [esp+8],13
mov [esp+12],esi
call 0x9a1b0
mov [esp],esi
mov esi,eax
call 0x9a190
cmp esi,12
jne consume
mov eax,[esp+16]
mov ecx,[esp+20]
mov edx,[esp+24]
call 0x449300
consume:
mov [esp],edi
call 0x9a1d0
restore:
add esp,0x2c
popad
resume:
jmp 0x994c0
# Section: common 0x449200
# glReadPixels x=0 y=0 GL_RGBA GL_UNSIGNED_BYTE. Limit each pipe response
# for a full 1024x1820 photo without changing the pixels or their order.
cmp dword ptr [esp+4],0
jne native
cmp dword ptr [esp+8],0
jne native
cmp dword ptr [esp+24],0x1401
jne native
cmp dword ptr [esp+12],1024
jne native
cmp dword ptr [esp+16],1820
jne native
cmp dword ptr [esp+20],0x1908
jne native
push ebp
mov ebp,esp
push edi
push esi
and esp,-16
sub esp,32
mov edi,[ebp+32]
xor esi,esi
next:
mov eax,1820
sub eax,esi
mov ecx,8
cmp eax,ecx
cmovg eax,ecx
mov dword ptr [esp],0
mov [esp+4],esi
mov dword ptr [esp+8],1024
mov [esp+12],eax
mov dword ptr [esp+16],0x1908
mov dword ptr [esp+20],0x1401
mov [esp+24],edi
call 0x99a70
add esi,8
add edi,32768
cmp esi,1820
jl next
lea esp,[ebp-8]
pop esi
pop edi
pop ebp
ret
native:
jmp 0x99a70
# Section: connected 0x449300
# This edition accepts two fixed operations only. Balances always come
# from MemberGetCommonItem on the authenticated server.
push ebp
mov ebp,esp
and esp,-16
sub esp,16
cmp eax,1
jne coins
call 0xa2750
jmp done
coins:
cmp eax,2
jne done
call 0x9edd0
test eax,eax
jz done
mov [esp],eax
mov dword ptr [esp+4],61400
mov dword ptr [esp+8],0x47525653
call 0x9fb80
done:
leave
ret
# Section: common 0x449400
# A Player Club refresh does not require opening the native shop.
# On a normal menu check the local command file once every 16 header ticks.
# There is no network traffic without a pending command. Quests have no HUD,
# so an order made mid-battle waits for the next menu automatically.
cmp dword ptr [ebx+0x16794],0
jg 0x449100
dec dword ptr [ebx+0x16794]
test byte ptr [ebx+0x16794],15
jne resume
mov dword ptr [ebx+0x16794],1
jmp 0x449100
resume:
jmp 0x994c0
# Section: connected 0x449440
# CYItemPanel::SetupItem normally returns early when the master ID has
# not changed. Recheck the visible row every eighth HUD tick. Only a
# changed count needs the stock Use button and text update. No scrolling,
# reloading the scene or replacing the other rows.
test eax,eax
je 0x1b1de3
test byte ptr [ebx+0x16794],7
jne 0x1b1de3
call 0x9e4c0
mov ecx,[esi+0x230]
mov ecx,[ecx+8]
mov [esp+4],ecx
mov [esp],eax
call 0x9f500
cmp eax,[esi+0x23c]
je 0x1b1de3
jmp 0x1b1d08
# Section: connected 0x449500
ret
# Section: offline 0x449300
# UINT_MAX,0,0 is the offline read-only request. The complete snapshot is
# written before the HUD consumes the signal, even before a first purchase.
cmp eax,-1
jne change
or ecx,edx
jz 0x449500
ret
change:
# Absolute counts make retry idempotent. Item 5 is total Gems and 4 is free.
# Never change item 3 (paid Gems), nor treat a connected command (1/2,0,0)
# as an offline request to zero coins or friend points.
test eax,eax
jz done
cmp eax,2
ja item
test ecx,ecx
jnz item
# The Club may spend the exact last coin or FP. A reserved marker in the
# unused free-Gems field distinguishes this from the two connected commands.
cmp edx,-1
jne done
xor edx,edx
item:
cmp eax,3
je done
cmp eax,4
je done
cmp ecx,999999999
ja done
cmp edx,ecx
ja done
pushad
sub esp,12
mov esi,eax
mov edi,ecx
mov [esp],edx
call 0x994c0
cmp dword ptr [eax+0x3ac],143
jne restore
mov ecx,[eax+0x3b4]
test ecx,ecx
jz restore
xor edx,edx
next:
mov eax,[ecx+edx*4]
test eax,eax
jz restore
cmp [eax+8],esi
jne free
mov [eax+12],edi
jmp advance
free:
cmp esi,5
jne advance
cmp dword ptr [eax+8],4
jne advance
mov ebp,[esp]
mov [eax+12],ebp
advance:
inc edx
cmp edx,143
jb next
call 0x449500
restore:
add esp,12
popad
done:
ret
# Section: offline 0x449500
# Snapshot all 143 rows when requested, on shop open and after a purchase.
pushad
sub esp,0x49c
call 0x994c0
cmp dword ptr [eax+0x3ac],143
jne done
mov esi,[eax+0x3b4]
test esi,esi
jz done
xor edi,edi
next:
mov eax,[esi+edi*4]
test eax,eax
jz done
mov ecx,[eax+8]
mov edx,[eax+12]
mov [esp+edi*8+0x10],ecx
mov [esp+edi*8+0x14],edx
inc edi
cmp edi,143
jb next
lea eax,[ebx+0x1a124]
lea ecx,[ebx+0x1a168]
mov [esp],eax
mov [esp+4],ecx
call 0x9a170
test eax,eax
jz done
mov edi,eax
lea eax,[esp+16]
mov [esp],eax
mov dword ptr [esp+4],1
mov dword ptr [esp+8],1144
mov [esp+12],edi
call 0x9a1c0
mov [esp],edi
call 0x9a190
done:
add esp,0x49c
popad
ret
# Section: common 0x449600
# Only an attached desktop bridge publishes the private menu marker.
# A browser or native Android window retains the original local shop.
push ebp
mov ebp,esp
and esp,-16
sub esp,16
lea eax,[ebx+0x1a1a4]
lea ecx,[ebx+0x1a164]
mov [esp],eax
mov [esp+4],ecx
call 0x9a170
test eax,eax
jz done
mov [esp],eax
call 0x9a190
mov eax,1
done:
leave
ret
# Section: common 0x449640
# Shop::SQM_TopMenu dispatches the first row with the tapped CYButton in
# EAX. Read the tap in this same frame, before the next scene update.
mov esi,eax
call 0x449600
test eax,eax
jz native
# CYObject::GetTouchRateX uses (touchX - rect.x) / rect.width. Compare
# the equivalent 2 * offset against width, independent of render scale.
movss xmm0,[esi+0x214]
subss xmm0,[esi+0x200]
addss xmm0,xmm0
ucomiss xmm0,[esi+0x208]
jb items
call 0x449000
jmp 0x1d58e5
items:
call 0x449060
jmp 0x1d58e5
native:
# The browser and standalone clients still show the single Item Shop row.
mov eax,[ebx-0x5f8]
jmp 0x1d58d4
# Section: connected 0x4496a0
call 0x449600
test eax,eax
jnz 0x449000
cmp dword ptr [esi+0x3c],4
je 0x4496e0
sub esp,12
mov [esp],esi
mov dword ptr [esp+4],61400
mov dword ptr [esp+8],0x47525653
call 0x9fb80
add esp,12
ret
# Section: offline 0x4496a0
call 0x449600
test eax,eax
jnz 0x449000
jmp 0x4496e0
# Section: common 0x4496e0
mov eax,esi
jmp 0x449720
# Section: common 0x449700
# Gacha shortcut receives the HUD in EAX.
push eax
call 0x449600
test eax,eax
pop eax
jnz 0x449000
jmp 0x449720
# Section: common 0x449720
sub esp,12
mov [esp],eax
mov dword ptr [esp+4],61500
mov dword ptr [esp+8],0
call 0x9fb80
add esp,12
ret
# Section: offline 0x449760
# Off desktop create the native, informational one-button task below.
call 0x449600
test eax,eax
jz standard
call 0x449040
jmp 0x198f9e
standard:
mov dword ptr [esp],0x58
jmp 0x198f70
# Section: connected 0x449760
# CTTaskTitle with zero SysInfoGetList rows uses the same cleanup as Close.
# Restore the title pointer after the version text renderer borrowed ESI.
mov esi,dword ptr [ebp+8]
jmp 0x2632b1
