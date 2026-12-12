# Optional Home preview for the verified connected and Offline x86 engines.
# Assembled at virtual address 0x447000. EBX holds that engine's GOT base.
# This source is kept alongside the compiled instructions used by the Python tool.
# Native objects and archive handles belong to the Home task that captured slot 0.
#
# State offsets: 0 sprite, 4 owner, 8 character, 0x0c model, 0x10 camera,
# 0x14 framebuffer, 0x18 load stage, 0x1c original texture, 0x20 original UVs,
# 0x30 head archive, 0x34 costume archive, 0x38 common animation archive,
# 0x3c initialization checkpoint, 0x40 saved card ID, 0x48 costume model,
# 0x4c costume color, 0x50 rarity, 0x54 currently displayed live texture,
# 0x58 backdrop archive, 0x5c backdrop model, 0x60 backdrop model ID,
# 0x64 squared horizontal camera distance,
# 0x70..0x11f the native SPictureData for this leader, valid across archive IO.
# Load stages are 0 unrequested, 1 waiting, 2 ready and 3 photo fallback.
#
# cdecl calls preserve EBX, ESI and EDI. Native functions receive arguments at
# [ESP], [ESP+4], and so on. The public entries preserve the stock call sites.
.equ OPERATOR_NEW, 0x99280
.equ OPEN_GL_GET, 0x992b0
.equ RESTORE_FRAMEBUFFER, 0xb54c0
.equ GL_IS_ENABLED, 0x99950
.equ GL_ENABLE, 0x99960
.equ GL_DISABLE, 0x99990
.equ GL_VIEWPORT, 0x999a0
.equ GL_GET_INTEGER, 0x99f00
.equ CLEAR_MEMORY, 0x9a080
.equ GET_LOCAL_FILE_PATH, 0x9a7a0
.equ FILE_EXISTS, 0x9a7b0
.equ FIND_ARCHIVE_ENTRY, 0x9b120
.equ CAMERA_UPDATE_MATRIX, 0x9b300
.equ ARCHIVE_LOADS_READY, 0x9cb40
.equ ARCHIVE_LOADER_EXISTS, 0x9cb60
.equ ARCHIVE_LOADER_CONSTRUCTOR, 0x9cb90
.equ BUL_MODEL_CONSTRUCTOR, 0x9c2b0
.equ BUL_MODEL_LOAD_ARC, 0x9c2c0
.equ BUL_MODEL_SET_ANIMATION, 0x9fd70
.equ BACKDROP_MOVE, 0x9ffd0
.equ BACKDROP_CLEAR_BLEND, 0xa0760
.equ BACKDROP_DRAW, 0x141270
.equ HAS_COSTUME_RARITY, 0x9dbe0
.equ GET_COSTUME_RARITY, 0x9dbf0
.equ FORMAT_STRING, 0x9dc70
.equ MODEL_SET_MOTION, 0x9de90
.equ RELEASE_ARCHIVE_MOTIONS, 0x9e320
.equ REGISTER_ARCHIVE_MOTIONS, 0x9e3d0
.equ MENU_ANIMATION_DONE, 0x9e430
.equ GAME_DATA_GET, 0x9e4c0
.equ CONVERT_SAVED_PICTURE, 0x9e4e0
.equ MASTER_DATA_GET, 0x9e4f0
.equ FIND_MASTER_RECORD, 0x9e500
.equ CAMERA_INITIALIZE, 0xa0010
.equ MODEL_CONSTRUCTOR, 0xa0090
.equ MODEL_SET_SCALE, 0xa00a0
.equ MODEL_SET_ROTATION_Y, 0xa00b0
.equ MODEL_SET_COSTUME_COLOR, 0xa00c0
.equ MODEL_SET_FRAME, 0xa0100
.equ MODEL_SET_EXPRESSION, 0xa0110
.equ MODEL_SET_LOOK_MODE, 0xa0120
.equ RENDER_TARGET_CREATE, 0xa1790
.equ RENDER_TARGET_DELETE, 0xaafd0
.equ RENDER_TARGET_BEGIN, 0xb2420
.equ RENDER_TARGET_END, 0xb2560
.equ RENDER_TARGET_TEXTURE, 0xb2700
.equ SAVE_FRAMEBUFFER, 0xb5470
.equ FIND_SKELETAL_MOTION, 0xedf10
.equ MODEL_ADVANCE, 0x1203e0
.equ MODEL_DRAW, 0x122a80
.equ FIND_SAVED_CARD, 0x1eb480
.equ STRING_CONSTRUCT, 0x2b8ab0
.equ STRING_DESTROY, 0x2b8f10
.equ RUN_ORIGINAL_PHOTO_DRIFT, 0x418740
.equ ADD_HOME_PAGE_ITEM, 0x9e4b0
.equ STATE, 0x16634
.equ PICTURE, 0x70
.equ COSTUME_PATH, 0x184a4
.equ MOTION, 0x184b2
.equ BODY_NSR, 0x184c3
.equ BODY_SSR, 0x184d2
.equ BODY_UR, 0x184e1
.equ IDLE_MOTION, 0x184ef
.equ BACKDROP_PATH, 0x18501
.equ BACKDROP_MODEL, 0x1850f
.equ ACCESSORY_MODEL, 0x1851f

frame_entry:
    .byte 0x47,0x52,0x46,0x30
    push ebp
    mov ebp, esp
    push esi
    push edi
    and esp, -16
    sub esp, 0x60
    lea edi, [ebx + STATE]
    cmp esi, dword ptr [edi + 4]
    jne frame_exit
    # Home::Update enters 3 when Expand is pressed and 4 while the HUD
    # is hidden. Both keep the same card sprite. Keep its camera instead
    # of putting the original (possibly close-up) photo back for one frame
    # or for the whole expanded view. A tap returns directly to state 1.
    mov eax, dword ptr [esi + 0x2c]
    cmp eax, 1
    je check_page
    cmp eax, 3
    je check_page
    cmp eax, 4
    je check_page
    # State 2 slides the visible Home card off screen. Keep advancing the
    # current preview without starting a new model load during the slide.
    cmp eax, 2
    jne frame_exit
    cmp dword ptr [edi + 0x54], 0
    je frame_exit
check_page:
    mov eax, [esi + 0x88]
    test eax, eax
    je frame_exit
    cmp dword ptr [eax + 0x250], 0
    jne frame_exit
    mov eax, dword ptr [edi]
    test eax, eax
    je frame_exit
    cmp eax, dword ptr [esi + 0x8c]
    jne frame_exit
    test byte ptr [eax + 0x1fb], 0x10
    je frame_exit

    cmp dword ptr [edi + 0x18], 2
    je render_model
    cmp dword ptr [edi + 0x18], 1
    je wait_archives
    cmp dword ptr [edi + 0x18], 0
    jne frame_exit

    mov ecx, dword ptr [edi + 8]
    cmp ecx, 1
    jb frame_exit
    cmp ecx, 8
    ja frame_exit

    mov dword ptr [edi + 0x18], 3
    call GAME_DATA_GET
    mov dword ptr [esp], eax
    mov eax, dword ptr [edi + 0x40]
    mov dword ptr [esp + 4], eax
    mov eax, dword ptr [edi + 0x44]
    mov dword ptr [esp + 8], eax
    call FIND_SAVED_CARD
    test eax, eax
    je frame_exit
    # Let the game resolve pose, expression and background master IDs. The
    # stored pose ID isn't necessarily the motion number in the archive.
    mov dword ptr [esp + 0x50], eax
    call GAME_DATA_GET
    mov dword ptr [esp], eax
    lea esi, [edi + PICTURE]
    mov dword ptr [esp + 4], esi
    mov eax, dword ptr [esp + 0x50]
    mov dword ptr [esp + 8], eax
    call CONVERT_SAVED_PICTURE
    cmp dword ptr [esi + 0x44], 23
    jb frame_exit
    cmp dword ptr [esi + 0x44], 3049
    ja frame_exit
    cmp dword ptr [esi + 0x50], 4
    ja frame_exit
    # Reject missing or malformed camera data before passing it to GL.
    # Only the frame, model transform, look vectors and camera are floats.
    cmp dword ptr [esi + 0x54], 0x461c4000
    ja frame_exit
    mov ecx, 0x58
validate_transform:
    mov eax, dword ptr [esi + ecx]
    and eax, 0x7fffffff
    cmp eax, 0x461c4000
    ja frame_exit
    add ecx, 4
    cmp ecx, 0x80
    jne check_camera_end
    mov ecx, 0x88
check_camera_end:
    cmp ecx, 0xa0
    jb validate_transform
    movups xmm0, xmmword ptr [esi + 0x88]
    movups xmm1, xmmword ptr [esi + 0x94]
    subps xmm0, xmm1
    mulps xmm0, xmm0
    movhlps xmm1, xmm0
    addss xmm0, xmm1
    # Near-vertical shots (XZ squared <= 1e-6) have no reliable yaw.
    mov eax, 0x358637bd
    movd xmm1, eax
    ucomiss xmm0, xmm1
    jbe frame_exit
    movss dword ptr [edi + 0x64], xmm0
    call MASTER_DATA_GET
    mov dword ptr [esp], eax
    mov eax, dword ptr [esi + 0x2c]
    mov dword ptr [esp + 4], eax
    mov dword ptr [esp + 8], 0
    call FIND_MASTER_RECORD
    test eax, eax
    je frame_exit
    mov ecx, dword ptr [eax + 0x28]
    cmp ecx, 1
    jb frame_exit
    cmp ecx, 9999
    ja frame_exit
    mov dword ptr [edi + 0x48], ecx
    mov ecx, dword ptr [eax + 0x2c]
    mov dword ptr [edi + 0x4c], ecx

    mov ecx, dword ptr [esi + 0x48]
    cmp ecx, 1
    jb frame_exit
    cmp ecx, 7
    ja frame_exit
    mov dword ptr [edi + 0x60], ecx
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    mov dword ptr [esp + 4], 0x20
    lea eax, [ebx + BACKDROP_PATH]
    mov dword ptr [esp + 8], eax
    mov dword ptr [esp + 0xc], ecx
    call FORMAT_STRING
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    call acquire_arc
    test edx, edx
    je frame_exit
    mov dword ptr [edi + 0x58], eax

    mov ecx, dword ptr [edi + 8]
    lea eax, [esp + 0x20]
    mov dword ptr [eax], 0x632f6863
    mov dword ptr [eax + 4], 0x2e303068
    mov dword ptr [eax + 8], 0x00737a6c
    add cl, 0x30
    mov byte ptr [eax + 6], cl
    mov dword ptr [esp], eax
    call acquire_arc
    test edx, edx
    je frame_exit
    mov dword ptr [edi + 0x30], eax

    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    mov dword ptr [esp + 4], 0x20
    lea eax, [ebx + COSTUME_PATH]
    mov dword ptr [esp + 8], eax
    mov eax, dword ptr [edi + 0x48]
    mov dword ptr [esp + 0xc], eax
    call FORMAT_STRING
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    call acquire_arc
    test edx, edx
    je frame_exit
    mov dword ptr [edi + 0x34], eax

    lea eax, [ebx + MOTION]
    mov dword ptr [esp], eax
    call acquire_arc
    test edx, edx
    je frame_exit
    mov dword ptr [edi + 0x38], eax
    mov dword ptr [edi + 0x18], 1
    jmp frame_exit

wait_archives:
    call ARCHIVE_LOADS_READY
    test al, al
    je frame_exit
    mov dword ptr [edi + 0x18], 3
    mov dword ptr [edi + 0x3c], 1

    lea eax, [esp + 0x20]
    mov dword ptr [eax], 0x30306863
    mov dword ptr [eax + 4], 0x6d75622e
    mov byte ptr [eax + 8], 0
    mov ecx, dword ptr [edi + 8]
    add cl, 0x30
    mov byte ptr [eax + 3], cl
    mov dword ptr [esp], eax
    call lookup_archive_entry
    test eax, eax
    je frame_exit
    inc dword ptr [edi + 0x3c]

    mov eax, dword ptr [edi + 0x48]
    mov dword ptr [esp], eax
    mov eax, dword ptr [edi + 0x50]
    mov dword ptr [esp + 4], eax
    call HAS_COSTUME_RARITY
    test al, al
    jne body_suffix
    mov eax, dword ptr [edi + 0x48]
    mov dword ptr [esp], eax
    call GET_COSTUME_RARITY
    mov dword ptr [edi + 0x50], eax

body_suffix:
    mov eax, dword ptr [edi + 0x50]
    lea ecx, [ebx + BODY_NSR]
    cmp eax, 4
    jb verify_body
    lea ecx, [ebx + BODY_SSR]
    je verify_body
    cmp eax, 5
    jne frame_exit
    lea ecx, [ebx + BODY_UR]

verify_body:
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    mov dword ptr [esp + 4], 0x20
    mov dword ptr [esp + 8], ecx
    mov eax, dword ptr [edi + 0x48]
    mov dword ptr [esp + 0xc], eax
    call FORMAT_STRING
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    call lookup_archive_entry
    test eax, eax
    je frame_exit
    inc dword ptr [edi + 0x3c]

    # SetCharacterAnim may look up the idle motion internally on failure.
    # Verify that dependency, but never display that substituted animation.
    call REGISTER_ARCHIVE_MOTIONS
    lea eax, [ebx + IDLE_MOTION]
    mov dword ptr [esp], eax
    mov dword ptr [esp + 4], 0
    call FIND_SKELETAL_MOTION
    test eax, eax
    je frame_exit
    inc dword ptr [edi + 0x3c]

    # Hand props use separate acNN models inside co_motion. Higher IDs
    # select costume child nodes directly in CCharaModel::SetAccessories.
    mov ecx, dword ptr [edi + PICTURE + 0x4c]
    test ecx, ecx
    je verify_backdrop
    cmp ecx, 20
    ja verify_backdrop
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    mov dword ptr [esp + 4], 0x20
    lea eax, [ebx + ACCESSORY_MODEL]
    mov dword ptr [esp + 8], eax
    mov dword ptr [esp + 0xc], ecx
    call FORMAT_STRING
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    call lookup_archive_entry
    test eax, eax
    je frame_exit

verify_backdrop:
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    mov dword ptr [esp + 4], 0x20
    lea eax, [ebx + BACKDROP_MODEL]
    mov dword ptr [esp + 8], eax
    mov eax, dword ptr [edi + 0x60]
    mov dword ptr [esp + 0xc], eax
    call FORMAT_STRING
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    call lookup_archive_entry
    test eax, eax
    je frame_exit
    mov dword ptr [esp], 0x170
    call OPERATOR_NEW
    mov dword ptr [edi + 0x5c], eax
    mov esi, eax
    mov dword ptr [esp], esi
    call BUL_MODEL_CONSTRUCTOR
    mov eax, dword ptr [ebx - 0x9a4]
    add eax, 8
    mov dword ptr [esi], eax
    mov dword ptr [esi + 0x158], 0
    mov dword ptr [esi + 0x15c], 0
    mov byte ptr [esi + 0x160], 0
    mov dword ptr [esp], esi
    lea eax, [esp + 0x20]
    mov dword ptr [esp + 4], eax
    mov dword ptr [esp + 8], 0
    call BUL_MODEL_LOAD_ARC
    cmp byte ptr [esi + 0xd2], 0
    je frame_exit
    mov dword ptr [esp], esi
    call BACKDROP_CLEAR_BLEND
    mov eax, dword ptr [esi + 0x7c]
    test eax, eax
    je init_camera
    mov dword ptr [esp], esi
    mov dword ptr [esp + 4], eax
    mov dword ptr [esp + 8], 1
    call BUL_MODEL_SET_ANIMATION

init_camera:
    # Use the photo task's CCamera. CAnimCamera::UpdateView ignores the
    # saved positions when there is no animation track attached to it.
    mov dword ptr [esp], 0x480
    call OPERATOR_NEW
    mov dword ptr [edi + 0x10], eax
    mov esi, eax
    mov dword ptr [esp], eax
    mov dword ptr [esp + 4], 0
    mov dword ptr [esp + 8], 0x480
    call CLEAR_MEMORY
    mov eax, dword ptr [ebx - 0xdf8]
    inc dword ptr [eax]
    mov ecx, dword ptr [eax]
    mov dword ptr [esi + 0x10], ecx
    mov eax, dword ptr [ebx - 0xc6c]
    add eax, 8
    mov dword ptr [esi], eax
    mov dword ptr [esp], esi
    mov dword ptr [esp + 4], 540
    # Home draws the sprite behind the translucent HUD and footer. Its
    # projection spans the whole 9:16 photo, including those covered areas.
    mov dword ptr [esp + 8], 960
    call CAMERA_INITIALIZE
    # Only the Home camera changes. Preserve the saved shot for the card
    # viewer, and leave the normal wide presets (22+ units in XZ) intact.
    movups xmm0, xmmword ptr [edi + PICTURE + 0x88]
    movups xmm1, xmmword ptr [edi + PICTURE + 0x94]
    movss xmm2, dword ptr [edi + 0x64]
    mov eax, 0x43f20000
    movd xmm3, eax
    ucomiss xmm2, xmm3
    jae apply_home_camera

    # A close-up can lose the subject when the saved pose starts looping.
    # Keep the shot's azimuth. A distance of 32 also leaves room for hands
    # above the head when the saved animation enters its raised-arm poses.
    subps xmm0, xmm1
    sqrtss xmm2, xmm2
    mov eax, 0x42000000
    movd xmm3, eax
    divss xmm3, xmm2
    shufps xmm3, xmm3, 0
    mulps xmm0, xmm3
    movups xmm1, xmmword ptr [edi + PICTURE + 0x58]
    addps xmm0, xmm1
    movups xmmword ptr [esi + 0x1c], xmm0
    movups xmmword ptr [esi + 0x2c], xmm1

    # Follow the shot height within 8..9 units above the model origin,
    # leaving room for the HUD. Keep the eye four units above that point.
    movss xmm2, dword ptr [edi + PICTURE + 0x98]
    subss xmm2, dword ptr [edi + PICTURE + 0x5c]
    mov eax, 0x41000000
    movd xmm3, eax
    maxss xmm2, xmm3
    mov eax, 0x41100000
    movd xmm3, eax
    minss xmm2, xmm3
    addss xmm2, dword ptr [edi + PICTURE + 0x5c]
    movss dword ptr [esi + 0x30], xmm2
    mov eax, 0x40800000
    movd xmm3, eax
    addss xmm2, xmm3
    movss dword ptr [esi + 0x20], xmm2
    jmp home_lens
apply_home_camera:
    movups xmmword ptr [esi + 0x1c], xmm0
    movups xmmword ptr [esi + 0x2c], xmm1
home_lens:
    mov dword ptr [esi + 0x28], 0
    mov dword ptr [esi + 0x38], 0
    mov dword ptr [esi + 0x40c], 0x42140000
    mov dword ptr [esi + 0x410], 0x3f000000
    mov dword ptr [esi + 0x414], 0x447a0000
    mov dword ptr [esp], esi
    call CAMERA_UPDATE_MATRIX

    mov dword ptr [esp], 0x1310
    call OPERATOR_NEW
    mov dword ptr [edi + 0xc], eax
    mov esi, eax
    mov dword ptr [esp], esi
    mov eax, dword ptr [edi + 8]
    mov dword ptr [esp + 4], eax
    mov eax, dword ptr [edi + 0x48]
    mov dword ptr [esp + 8], eax
    mov eax, dword ptr [edi + 0x50]
    mov dword ptr [esp + 0xc], eax
    mov eax, dword ptr [edi + PICTURE + 0x4c]
    mov dword ptr [esp + 0x10], eax
    call MODEL_CONSTRUCTOR
    mov dword ptr [esp], esi
    mov dword ptr [esp + 4], 0xbf800000
    call MODEL_SET_SCALE
    movss xmm0, dword ptr [edi + PICTURE + 0x64]
    mulss xmm0, dword ptr [ebx - 0x1648a8]
    movss dword ptr [esp + 4], xmm0
    mov dword ptr [esp], esi
    call MODEL_SET_ROTATION_Y
    movq xmm0, qword ptr [edi + PICTURE + 0x58]
    movq qword ptr [esi + 0x50], xmm0
    mov eax, dword ptr [edi + PICTURE + 0x60]
    mov dword ptr [esi + 0x58], eax
    mov dword ptr [esp], esi
    mov eax, dword ptr [edi + PICTURE + 0x44]
    mov dword ptr [esp + 4], eax
    mov dword ptr [esp + 8], 1
    mov dword ptr [esp + 0xc], 0x3f800000
    mov dword ptr [esp + 0x10], 1
    call MODEL_SET_MOTION
    test al, al
    je frame_exit
    mov dword ptr [esp], esi
    mov eax, dword ptr [edi + PICTURE + 0x54]
    mov dword ptr [esp + 4], eax
    call MODEL_SET_FRAME
    mov dword ptr [esp], esi
    mov eax, dword ptr [edi + PICTURE + 0x50]
    mov dword ptr [esp + 4], eax
    call MODEL_SET_EXPRESSION
    # Home has no interactive camera to update the shot's fixed look target.
    # Mode 4 keeps the motion's own head and eye tracks from the first tick.
    # Otherwise HeadMoving/EyeMoving blend in a stale (often zero) target.
    mov dword ptr [esp], esi
    mov dword ptr [esp + 4], 4
    call MODEL_SET_LOOK_MODE
    mov byte ptr [esi + 0x2c4], 1
    mov dword ptr [esp], esi
    mov dword ptr [esp + 4], 0
    call MODEL_ADVANCE
    movups xmm0, xmmword ptr [edi + PICTURE + 0x68]
    movups xmm1, xmmword ptr [edi + PICTURE + 0x74]
    movups xmmword ptr [esi + 0x1e4], xmm0
    movups xmmword ptr [esi + 0x1f4], xmm1
    mov dword ptr [esi + 0x1f0], 0
    mov dword ptr [esi + 0x200], 0
    mov dword ptr [esp], esi
    mov eax, dword ptr [edi + 0x4c]
    mov dword ptr [esp + 4], eax
    call MODEL_SET_COSTUME_COLOR

    # Match the 720p viewport on HD clients. Avoid the extra rasterization
    # on 540p clients and retry at base resolution if allocation fails.
    lea eax, [esp + 0x20]
    mov dword ptr [esp], 0xba2
    mov dword ptr [esp + 4], eax
    call GL_GET_INTEGER
    cmp dword ptr [esp + 0x28], 720
    jb base_resolution
    mov dword ptr [esp], 720
    mov dword ptr [esp + 4], 1280
    mov dword ptr [esp + 8], 0x1907
    mov dword ptr [esp + 0xc], 0
    call RENDER_TARGET_CREATE
    test eax, eax
    jne target_ready
base_resolution:
    mov dword ptr [esp], 540
    mov dword ptr [esp + 4], 960
    mov dword ptr [esp + 8], 0x1907
    mov dword ptr [esp + 0xc], 0
    call RENDER_TARGET_CREATE
    test eax, eax
    je frame_exit
target_ready:
    mov dword ptr [edi + 0x14], eax
    mov dword ptr [eax + 4], 0x3e0f5c29
    mov dword ptr [eax + 8], 0x3dd70a3d
    mov dword ptr [eax + 0xc], 0x3e6b851f
    mov dword ptr [eax + 0x10], 0x3f800000
    mov dword ptr [edi + 0x18], 2

render_model:
    mov eax, dword ptr [edi]
    mov ecx, dword ptr [eax + 0x224]
    cmp ecx, dword ptr [edi + 0x54]
    jne remember_photo
    test ecx, ecx
    jne render_state
remember_photo:
    mov dword ptr [edi + 0x1c], ecx
    movups xmm0, xmmword ptr [eax + 0x240]
    movups xmmword ptr [edi + 0x20], xmm0

render_state:
    mov eax, dword ptr [ebx - 0xc68]
    mov ecx, dword ptr [eax]
    mov dword ptr [esp + 0x50], ecx
    mov esi, dword ptr [edi + 0x10]
    mov dword ptr [eax], esi

    # COpenGL::Update exposes the elapsed time in milliseconds at +0x68.
    # Play 30 motion frames per second regardless of the display rate.
    # Bound a resume or loading stall to one step, never a jump in pose.
    call OPEN_GL_GET
    movss xmm0, dword ptr [eax + 0x68]
    mov eax, 0x3cf5c28f
    movd xmm1, eax
    mulss xmm0, xmm1
    xorps xmm1, xmm1
    maxss xmm0, xmm1
    minss xmm0, dword ptr [ebx - 0x16490c]
    movss dword ptr [esp + 0x58], xmm0
    mov eax, dword ptr [edi + 0x5c]
    mov dword ptr [esp], eax
    movss dword ptr [esp + 4], xmm0
    call BACKDROP_MOVE
    mov esi, dword ptr [edi + 0xc]
    mov dword ptr [esp], esi
    mov eax, dword ptr [esp + 0x58]
    mov dword ptr [esp + 4], eax
    call MODEL_ADVANCE

    lea eax, [esp + 0x20]
    mov dword ptr [esp], 0xba2
    mov dword ptr [esp + 4], eax
    call GL_GET_INTEGER
    mov dword ptr [esp], 0xc11
    call GL_IS_ENABLED
    mov byte ptr [esp + 0x54], al
    mov dword ptr [esp], 0xc11
    call GL_DISABLE
    mov dword ptr [esp], 0xb44
    call GL_IS_ENABLED
    mov byte ptr [esp + 0x55], al
    call SAVE_FRAMEBUFFER
    mov eax, dword ptr [edi + 0x14]
    mov dword ptr [esp], eax
    call RENDER_TARGET_BEGIN
    mov eax, dword ptr [edi + 0x5c]
    mov dword ptr [esp], eax
    call BACKDROP_DRAW
    mov dword ptr [esp], esi
    call MODEL_DRAW
    mov eax, dword ptr [edi + 0x14]
    mov dword ptr [esp], eax
    call RENDER_TARGET_END
    call RESTORE_FRAMEBUFFER
    mov eax, dword ptr [ebx - 0xc68]
    mov ecx, dword ptr [esp + 0x50]
    mov dword ptr [eax], ecx
    cmp byte ptr [esp + 0x55], 0
    je restore_scissor
    mov dword ptr [esp], 0xb44
    call GL_ENABLE

restore_scissor:
    cmp byte ptr [esp + 0x54], 0
    je restore_viewport
    mov dword ptr [esp], 0xc11
    call GL_ENABLE

restore_viewport:
    movups xmm0, xmmword ptr [esp + 0x20]
    movups xmmword ptr [esp], xmm0
    call GL_VIEWPORT
    mov eax, dword ptr [edi + 0x14]
    mov dword ptr [esp], eax
    call RENDER_TARGET_TEXTURE
    test eax, eax
    je frame_exit
    mov ecx, dword ptr [edi]
    mov dword ptr [ecx + 0x224], eax
    mov dword ptr [edi + 0x54], eax
    mov dword ptr [ecx + 0x240], 0x3f800000
    mov dword ptr [ecx + 0x244], 0xbf800000
    mov dword ptr [ecx + 0x248], 0
    mov dword ptr [ecx + 0x24c], 0x3f800000

    lea esp, [ebp - 8]
    pop edi
    pop esi
    pop ebp
    jmp OPEN_GL_GET

frame_exit:
    mov ecx, dword ptr [ebp - 4]
    call restore_photo
    lea esp, [ebp - 8]
    pop edi
    pop esi
    pop ebp
    jmp RUN_ORIGINAL_PHOTO_DRIFT

# Both CreateCard paths converge here with [ESP+8] holding the new sprite.
capture_page_entry:
    .byte 0x47,0x52,0x46,0x31
    cmp dword ptr [esp + 0x18], -1
    jne capture_page_exit
    mov eax, dword ptr [ebp + 8]
    cmp dword ptr [ebx + STATE + 4], 0
    jne capture_page_exit
    mov dword ptr [ebx + STATE + 4], eax
    mov eax, dword ptr [esp + 8]
    mov dword ptr [ebx + STATE], eax
    mov eax, dword ptr [esp + 0xb8]
    mov dword ptr [ebx + STATE + 8], eax
    mov eax, dword ptr [esp + 0x44]
    mov dword ptr [ebx + STATE + 0x40], eax
    mov eax, dword ptr [esp + 0x48]
    mov dword ptr [ebx + STATE + 0x44], eax
    mov eax, dword ptr [esp + 0xbc]
    mov dword ptr [ebx + STATE + 0x50], eax
capture_page_exit:
    jmp ADD_HOME_PAGE_ITEM

destroy_entry:
    .byte 0x47,0x52,0x46,0x32
    cmp esi, dword ptr [ebx + STATE + 4]
    jne destroy_exit
    push ebp
    mov ebp, esp
    push edi
    push esi
    and esp, -16
    sub esp, 0x20
    lea edi, [ebx + STATE]
    mov ecx, esi
    call restore_photo
    mov eax, dword ptr [edi + 0xc]
    call delete_object
    mov eax, dword ptr [edi + 0x10]
    call delete_object
    mov eax, dword ptr [edi + 0x5c]
    call delete_object
    mov eax, dword ptr [edi + 0x14]
    mov dword ptr [esp], eax
    call RENDER_TARGET_DELETE
    call RELEASE_ARCHIVE_MOTIONS
    mov eax, dword ptr [edi + 0x38]
    call delete_object
    mov eax, dword ptr [edi + 0x34]
    call delete_object
    mov eax, dword ptr [edi + 0x30]
    call delete_object
    mov eax, dword ptr [edi + 0x58]
    call delete_object
    xor eax, eax
    mov ecx, 0x48
    rep stosd
    lea esp, [ebp - 8]
    pop esi
    pop edi
    pop ebp
    ret
destroy_exit:
    jmp RELEASE_ARCHIVE_MOTIONS

# State 2 checks the native animation just before deleting the card sprites.
# Detach the live texture at this point, after the last visible slide frame.
# Preserve the caller's single cdecl argument and the native result in EAX.
menu_exit_entry:
    .byte 0x47,0x52,0x46,0x33
    sub esp, 8
    push dword ptr [esp + 12]
    call MENU_ANIMATION_DONE
    add esp, 12
    test al, al
    je menu_exit_pending
    push edi
    push eax
    lea edi, [ebx + STATE]
    mov ecx, esi
    call restore_photo
    pop eax
    pop edi
menu_exit_pending:
    ret

# ECX is the active Home task. Photo drift expects its photo with the stock UVs.
restore_photo:
    mov edx, dword ptr [edi + 0x54]
    test edx, edx
    je photo_restored
    cmp ecx, dword ptr [edi + 4]
    jne photo_restored
    mov eax, dword ptr [ecx + 0x8c]
    test eax, eax
    je clear_live_texture
    cmp eax, dword ptr [edi]
    jne clear_live_texture
    cmp edx, dword ptr [eax + 0x224]
    jne clear_live_texture
    mov ecx, dword ptr [edi + 0x1c]
    mov dword ptr [eax + 0x224], ecx
    movups xmm0, xmmword ptr [edi + 0x20]
    movups xmmword ptr [eax + 0x240], xmm0
clear_live_texture:
    mov dword ptr [edi + 0x54], 0
photo_restored:
    ret

delete_object:
    test eax, eax
    je delete_done
    sub esp, 12
    mov ecx, dword ptr [eax]
    mov dword ptr [esp], eax
    call dword ptr [ecx + 4]
    add esp, 12
delete_done:
    ret

lookup_archive_entry:
    mov ecx, dword ptr [esp + 4]
    mov eax, dword ptr [ebx - 0xd14]
    mov eax, dword ptr [eax]
    test eax, eax
    je archive_lookup_done
    sub esp, 12
    mov dword ptr [esp], eax
    mov dword ptr [esp + 4], ecx
    call FIND_ARCHIVE_ENTRY
    add esp, 12
archive_lookup_done:
    ret

acquire_arc:
    push ebp
    mov ebp, esp
    push esi
    and esp, -16
    sub esp, 0x30
    mov eax, dword ptr [ebp + 8]
    lea ecx, [esp + 0x28]
    lea edx, [esp + 0x24]
    mov dword ptr [esp], edx
    mov dword ptr [esp + 4], eax
    mov dword ptr [esp + 8], ecx
    call STRING_CONSTRUCT
    lea eax, [esp + 0x24]
    mov dword ptr [esp], eax
    call ARCHIVE_LOADER_EXISTS
    xor esi, esi
    test al, al
    jne arc_acquired

    lea eax, [esp + 0x20]
    lea ecx, [esp + 0x24]
    sub esp, 0x10
    mov dword ptr [esp], eax
    mov dword ptr [esp + 4], ecx
    call GET_LOCAL_FILE_PATH
    sub esp, 4
    add esp, 0x10
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    call FILE_EXISTS
    mov byte ptr [esp + 0x18], al
    lea eax, [esp + 0x20]
    mov dword ptr [esp], eax
    call STRING_DESTROY
    cmp byte ptr [esp + 0x18], 0
    je arc_not_found

    mov dword ptr [esp], 0x38e4
    call OPERATOR_NEW
    mov esi, eax
    lea eax, [esp + 0x24]
    mov dword ptr [esp], esi
    mov dword ptr [esp + 4], eax
    call ARCHIVE_LOADER_CONSTRUCTOR
arc_acquired:
    mov byte ptr [esp + 0x18], 1
    jmp arc_cleanup
arc_not_found:
    mov byte ptr [esp + 0x18], 0
arc_cleanup:
    lea eax, [esp + 0x24]
    mov dword ptr [esp], eax
    call STRING_DESTROY
    movzx edx, byte ptr [esp + 0x18]
    mov eax, esi
    lea esp, [ebp - 4]
    pop esi
    pop ebp
    ret
