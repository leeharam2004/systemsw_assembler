# RV32 Assembler

### 어셈블러 제작 과정 및 결과 문서

본 과제는 AI를 사용하지 않은 부분과 AI를 사용한 부분을 나누었습니다.

다만, AI를 사용하지 않은 부분에서도 파이썬 라이브러리, 클래스 등 문법이나 제공되는 라이브러리를 적극적으로 사용하고자 검색 및 조언용으로 AI를 사용하였습니다.

AI를 사용하지 않은 부분은 noAI 브랜치, AI로 생성한 코드가 포함된 부분은 master로 분리하였습니다.



### 직접 구현한 부분

##### Parser.py 일부분

&#x20;Parser.py에서는 Parser 클래스 및 자식 클래스로 명령어, 지시어, 라벨을 파싱하도록 설계했습니다.

&#x20;처음 parser를 구현할 때, .s 파일을 스페이스 단위로 분리하고, 줄과 관계없이 각 명령어가 요구하는 인자 수, ','와 같은 기호들을 기준으로 명령어를 읽어들이는 방식을 시도했습니다.

&#x20;하지만 이 방식으로 설계하였을 때 이러한 기호들과 단어를 분리하는데 어려움이 있었고, AI 질의를 하며 어셈블리 언어에서는 C언어 등과는 다르게 줄바꿈을 통해 명령어가 분리되는 구조라는 사실을 알게 되었고, 최종적으로 각 줄에 대해 주석 -> 라벨 -> 니모닉 -> 인자 순으로 순차적으로 분리하는 방법을 채택했습니다.



&#x20;parser에서 assembler로 데이터를 보내기 위해 Parser 부모 클래스에 shared\_ins\_table와 shared\_sym\_table을 추가하였습니다.

&#x20;ins table은 text 부분의 명령어들을 순차적으로 저장하기 위해, sym table은 .word, .asciiz, 라벨, .equ 등 데이터 를 저장하기 위해 추가하였습니다. Symbol Table은 심볼명에 대한 주소를 액세스하는 경우가 많으므로 딕셔너리, Ins Table은 순차적으로 액세스하는 경우가 많으므로 List형태를 선택하였습니다.

&#x20;각 table에 들어가는 항목은 instructions.py의 InsEntry, SymEntry dataclass입니다.기존에는 parser에서 상대주소를 계산하지 않고 두 dataclass를 서로 상대의 주소를 저장하도록 하여 추후에 이 정보를 이용해 상대주소를 계산하려고 했지만, parser에서 이러한 상대주소의 계산을 바로 해도 지장이 없으며, 이러한 구조가 명령어가 아닌 데이터에 대한 라벨을 적용하기 더 수월하다는 사실을 알게 되어 상대 주소를 동시에 계산하는 형태로 변경하였습니다.



##### instructions.py 일부분

&#x20;앞서 설명한 dataclass를 제외하면 instructions.py에서 눈여겨볼 부분은 Oper 클래스입니다.

&#x20;isa\_RV32.py에서 이 Oper 클래스를 이용해 현재 구현하고자 하는 RV32 어셈블러의 명령어 리스트 및 인자의 수와 종류를 저장합니다. 또한 같은 클래스를 사용하여 파싱한 명령어를 실제 기계어로 바꾸는 형태를 설계했으며, 이는 AI로 구현할 때 \_encode 메서드의 형태로 구현하였습니다.



### AI의 도움을 받거나 맡겨 구현한 부분

&#x20;assembler.py 및 main.py 전체, parser.py의 .byte .half .word .ascii 등 데이터 저장 지시어, 문자열 처리, 상수식 처리 등의 기능 및 isa\_RV32.py의 명령어 작성은 AI에게 맡겨 작성했습니다.

>지금 push 했거든?  
>101번째 줄 # TODO: 나머지 지시어도 받아야됨  
>는 너한테 맡길려고 하는데  
>.word에서 라벨 나왔을때는 pass 2에서 해야될거같은데 이게 다른 부분이랑 연동이 돼야되는데 일단 pass2부분은 아직 만들지 않았으니까 구현하지 말고  
>나머지는 그냥 저 위치 안에서 구현가능할거 같은데  
>한번 어떻게 할건지 코드를 만들어서 설명해주라  



&#x20;와 같은 프롬프트를 사용해 설계를 완료한 후 프로그램 작성을 요청하고자 했지만 AI가 처음 제안한 설계에서 보완할 점을 찾을수 없어 AI가 처음 제안한 설계 그대로 프로그램을 작성했습니다.



AI에게 질문하거나 프로그램을 작성하는 과정에서 Claude 프로젝트 기능을 이용했는데, 주로 모르는 것을 물어봤던 프로젝트 전체 채팅은 공유가 불가능했고, GitHub 계정과 연동하여 코드 리뷰 및 작성을 담당한 프로젝트의 에이전트 채팅만 공유가 가능하여 아래에 공유 링크를 첨부합니다.

https://claude.ai/code/project/thread/cshk\_01Czf3kktqjieicHmSXKY2i2FwWwHfzLYrd7aCd44S9XWs



### 검증

1. 과제 ppt의 '스위치 → LED, 카운터 증가' 예제를 어셈블한 뒤 cpulator에 적용해 disassembly와 lst 파일의 내용이 일치하는지 확인했습니다.
2. 과제 프로그램 4개를 실행해 의도한 결과가 나오는지 확인했습니다.
3. AI를 이용해 프로그램이 잡아야 하는 오류 상황을 테스트할 수 있는 .s 파일을 만들고, 모든 오류가 나오는지 확인했습니다.

```

\# 실패해야 하는 경우 모음: 줄마다 오류 1개 (총 21개 나와야 정상, .bin 안 생김)

&#x20;       .equ    LEDR, 0xFF200000

&#x20;       .equ    LEDR, 0xFF200010        # \[재정의] .equ 재정의 불가

&#x20;       .globl  main                    # \[미정의 global] main 이 어디에도 정의 안 됨

&#x20;       .section .rodata                # \[알 수 없는 지시어]

&#x20;       .text

\_start: j       nowhere                 # \[미정의 라벨]

loop:   nop

loop:   nop                             # \[중복 라벨]

&#x20;       addi    t0, t0, 5000            # \[즉시값 범위] I형 -2048\~2047

&#x20;       lw      t0, 4096(sp)            # \[즉시값 범위] 로드 오프셋

&#x20;       slli    t0, t0, 32              # \[즉시값 범위] shamt 0\~31

&#x20;       li      t0, 0x100000000         # \[즉시값 범위] li 는 32비트까지

&#x20;       beq     t0, t1, 3               # \[홀수 오프셋] 분기 오프셋은 짝수

&#x20;       beq     t0, t1, far\_b           # \[분기 거리 초과] ±4 KiB 밖

&#x20;       jal     ra, far\_j               # \[점프 거리 초과] ±1 MiB 밖

&#x20;       lw      x32, 0(sp)              # \[잘못된 레지스터]

&#x20;       add     t0, t1                  # \[피연산자 개수]

&#x20;       fadd.s  f0, f1, f2              # \[알 수 없는 명령]

&#x20;       csrr    t0, sstatus             # \[알 수 없는 CSR] S모드 CSR 은 대상 아님

&#x20;       .space  5000

far\_b:  nop

&#x20;       .space  1048580

far\_j:  nop



&#x20;       .data

&#x20;       .byte   256                     # \[.byte 범위] -128\~255

&#x20;       .byte   1

&#x20;       .half   2                       # \[.half 정렬] 바로 위 .byte 1 때문에 홀수 주소

table:  .word   task\_a                  # \[미정의 라벨] .word 라벨

&#x20;       .asciz  "a\\q"                   # \[잘못된 이스케이프]



&#x20;       .bss

buf:    .word   1                       # \[.bss 값 지시어] .bss 는 .space 만

```

```

error: 'main'이(가) .global로 선언됐지만 정의되지 않았습니다

error: line 3: 이미 정의된 심볼: LEDR

error: line 5: 잘못된 Directive: section

error: line 7: 정의되지 않은 심볼: nowhere

error: line 9: 중복 라벨: loop

error: line 10: 'addi' 즉시값 범위 초과: 5000 (-2048\~2047)

error: line 11: 'lw' 즉시값 범위 초과: 4096 (-2048\~2047)

error: line 12: 'slli' 즉시값 범위 초과: 32 (0\~31)

error: line 13: li 값이 32비트 범위를 벗어남: 4294967296

error: line 14: 'beq' 오프셋은 짝수여야 합니다: 3

error: line 15: 'beq' 즉시값 범위 초과: 5008 (-4096\~4094)

error: line 16: 'jal' 즉시값 범위 초과: 1053588 (-1048576\~1048574)

error: line 17: 잘못된 레지스터: x32

error: line 18: 'add'의 피연산자는 3개여야 합니다 (받은 것: 2개)

error: line 19: 알 수 없는 명령어: fadd.s

error: line 20: 알 수 없는 CSR: sstatus

error: line 27: .byte 범위 초과: 256

error: line 29: .half가 2바이트 정렬이 아닙니다 (.align 1 필요)

error: line 30: 정의되지 않은 심볼: task\_a

error: line 31: 지원하지 않는 이스케이프: \\q

error: line 34: .bss에서는 .space/.align만 쓸 수 있습니다 (.word)

21개의 오류 - .bin을 만들지 않았습니다

```

