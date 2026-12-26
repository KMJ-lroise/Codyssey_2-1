# 나만의 용돈 기입장

코디세이 2-1 미션으로 만드는 파이썬 프로그램입니다. 받은 돈과 쓴 돈을 기록하고, 한 달 동안 얼마가 남았는지 확인할 수 있도록 만들고 있어요.

먼저 `check`로 연습해 보고, 실제로 저장하려면 `add`를 사용하세요.

## 첫 화면 열기

파이썬 3.10 이상이 필요해요. 따로 설치할 라이브러리는 없어요.

1. 이 저장소를 내려받아요. ZIP 파일로 받았다면 압축을 풀어요.
2. 이 안내서와 `budget_app` 폴더가 나란히 있는 곳에서 터미널을 열어요. 터미널은 컴퓨터에 글자로 명령을 입력하는 창이에요.
3. 아래 한 줄을 입력하고 엔터를 눌러요.

```sh
python -m budget_app
```

처음에는 `data` 폴더에 파일 네 개를 만들어요. **[준비 완료]** 안내와 명령어 목록이 보이면 성공이에요. 다시 실행해도 이미 적어 둔 내용은 지우지 않아요.

## 입력 연습하기

```sh
python -m budget_app check
```

`check`는 입력한 값이 맞는지 검사해 달라는 뜻이에요. 다음 순서대로 한 줄씩 입력하고 엔터를 눌러 보세요.

| 질문 | 입력 예시 | 뜻 |
| --- | --- | --- |
| 날짜 | `2024-01-15` | 2024년 1월 15일 |
| 종류 | `expense` | 쓴 돈이에요. 받은 돈이면 `income`을 적어요. |
| 분류 | `food` | 먹는 데 쓴 돈이에요. |
| 금액 | `3000` | 3천 원이에요. 쉼표나 원 표시를 빼고 적어요. |
| 메모 | `떡볶이` | 무엇을 샀는지 적어요. 건너뛰려면 엔터를 눌러요. |
| 태그 | `간식,친구` | 나중에 찾기 쉽게 붙이는 이름표예요. 없어도 돼요. |

마지막에 이렇게 나오면 성공이에요.

```text
[검사 통과] 2024-01-15 | 쓴 돈 | food | 3,000원
```

연습한 내용은 기입장에 남지 않아요. 달력에 없는 날짜나 0원 등을 입력하면 프로그램이 이유와 고치는 방법을 보여 주고 끝나요. 같은 명령으로 다시 연습할 수 있어요.

## 기록은 어디에 보관하나요?

기본 위치는 명령을 실행한 곳의 `data` 폴더예요. 파일은 한글을 담을 수 있는 UTF-8 방식으로 저장해요. JSONL은 한 줄에 기록 한 건씩 담는 파일이에요.

| 파일 | 담는 내용 |
| --- | --- |
| `transactions.jsonl` | 받은 돈과 쓴 돈 |
| `categories.jsonl` | 용돈이나 식비 같은 분류 이름 |
| `budgets.jsonl` | 한 달 동안 쓰기로 정한 금액 |
| `recurring.jsonl` | 매달 반복할 기록의 규칙 |

분류 파일이 비어 있으면 아래 일곱 가지를 넣어 줘요. 나머지 파일은 처음에 비어 있어요.

| 입력할 이름 | 뜻 |
| --- | --- |
| `allowance` | 용돈 |
| `food` | 식비 |
| `transport` | 교통비 |
| `school` | 학용품 등 학교생활 비용 |
| `salary` | 월급 |
| `rent` | 월세 |
| `etc` | 기타 |

다른 폴더에서 연습하려면 다음처럼 입력하세요. `-data-dir`은 파일을 둘 폴더를 정하는 말이에요. `--data-dir`도 같은 뜻이에요.

```sh
python -m budget_app -data-dir practice check
```

이렇게 실행하면 `practice` 폴더를 사용해요. 다음에도 같은 폴더를 쓰려면 똑같이 지정해 주세요.

## 한 가지 기능만 알아보기

```sh
python -m budget_app add -help
```

`add`는 기록을 추가한다는 뜻이고, `-help`는 사용법을 보여 달라는 뜻이에요. 화면에 “받은 돈이나 쓴 돈을 기록해요.”라는 설명이 나와요. `-help` 대신 `--help` 또는 `-h`를 써도 돼요.

## 폴더 살펴보기

| 폴더 | 하는 일 |
| --- | --- |
| `budget_app/` | 프로그램을 시작하고 명령을 읽는 코드와 용돈 기록 양식이 있어요. |
| `data/` | 기입장 파일 네 개를 보관해요. |
| `backups/` | 기입장의 복사본을 보관해요. |
| `tests/` | 프로그램이 잘 작동하는지 자동으로 확인하는 코드가 있어요. |

이 저장소는 누구나 볼 수 있어요. 개인 기록과 백업을 실수로 올리지 않도록 기본 저장 폴더의 내용과 JSONL, CSV, ZIP 파일을 `.gitignore`에 등록했어요.

## 작동 확인하기

```sh
python -m unittest -v
```

임시 폴더에서 실행 화면과 입력 검사를 확인해요. 저장 중 문제가 생겨도 원래 기록이 남는지 시험해요. 마지막 줄에 `OK`가 나오면 검사를 모두 통과한 거예요.

## 기록을 추가하고 고치기

아래 명령은 한 줄씩 실행해요. `add`의 질문은 위의 입력 연습과 같아요. 성공하면 기록 번호가 나와요. `list`는 최근 날짜부터 기본 10개를 보여 줘요. 같은 날짜라면 나중에 적은 기록이 먼저 나와요.

```sh
python -m budget_app add
python -m budget_app list -limit 3
```

수정은 명령 뒤에 바꿀 항목만 붙이는 방식이에요. 아래의 `TX-예시`를 실제 기록 번호로 바꾸세요. 날짜, 종류, 분류, 금액, 메모, 태그에 각각 `-date`, `-type`, `-category`, `-amount`, `-memo`, `-tags`를 써요. 메모나 태그를 지울 때는 빈 따옴표를 써요.

```sh
python -m budget_app update --id TX-예시 --amount 3500 --memo "점심 떡볶이"
python -m budget_app update --id TX-예시 --tags ""
```

아래 명령은 해당 기록을 바로 지워요. 실행 전에 번호를 꼭 확인하세요.

```sh
python -m budget_app delete --id TX-예시
```

## 찾기, 한 달 요약, 예산, 분류

```sh
python -m budget_app search -from 2024-01-01 -to 2024-01-31 -type expense -category food -q 떡볶이 -tag 간식
python -m budget_app budget set --month 2024-01 --amount 50000
python -m budget_app budget show --month 2024-01
python -m budget_app summary --month 2024-01 --top 3
python -m budget_app category add
python -m budget_app category list
python -m budget_app category remove --name 문구류
```

검색은 필요한 조건만 남겨도 돼요. 시작일과 종료일도 포함하고, 함께 적은 조건을 모두 만족하는 기록을 찾아요. `-q`는 메모의 일부를, `-tag`는 태그 하나를 정확히 찾아요.

예산은 한 달에 쓸 돈의 한도예요. 5만 원을 정하고 6만 원을 쓰면 사용률은 120%이고, 요약에서 1만 원 초과 경고가 나와요. 잔액은 그달에 받은 돈에서 쓴 돈을 뺀 값이에요. `-top 3`은 지출이 가장 큰 세 분류를 보여 줘요.

분류 이름을 명령에 붙이지 않으면 프로그램이 물어봐요. 기록에 쓰는 분류와 마지막 하나 남은 분류는 지울 수 없어요.

## CSV 파일로 주고받기

CSV는 표의 각 칸을 쉼표로 나눈 파일이에요. 한 달이나 시작일과 종료일을 정해서 내보내세요. 이미 있는 파일을 덮어쓰지 않으므로 매번 새 이름을 써요.

```sh
python -m budget_app export --out january.csv --month 2024-01
python -m budget_app export --out week.csv --from 2024-01-01 --to 2024-01-07
python -m budget_app -data-dir practice import --from january.csv
```

마지막 명령은 별도의 연습용 기입장에 기록을 추가해요. **같은 파일을 두 번 가져오면 두 번 기록돼요.** 가져올 때마다 새 번호를 붙여요. 한 줄이라도 잘못됐다면 이번에 가져오는 기록 전체를 저장하지 않아요.

첫 줄에 항목 이름을 적고 UTF-8로 저장하세요. 아래는 예시예요.

```csv
date,type,category,amount,memo,tags
2024-01-01,income,allowance,50000,새해 용돈,
2024-01-03,expense,food,3000,떡볶이,"간식,친구"
```

| 항목 | 필수 여부 | 적는 내용 |
| --- | --- | --- |
| date | 필수 | 연도-월-일 |
| type | 필수 | income 또는 expense |
| category | 필수 | 가져올 기입장에 등록된 분류 |
| amount | 필수 | 1 이상의 정수 |
| memo | 선택 | 메모 |
| tags | 선택 | 쉼표로 나눈 태그 |

메모와 태그 열을 생략해도 돼요. 열 이름을 넣었다면 내용이 없는 칸도 쉼표로 구분하세요. 표 계산 프로그램으로 다른 사람이 만든 자료를 열 때는 수식이 실행되지 않도록 글자로 불러오세요.

## 매달 받는 용돈 자동으로 적기

매달 같은 금액을 받으면 규칙을 한 번만 등록해요. 예를 들어 매달 31일에 용돈 5만 원을 받는다면 아래처럼 입력해요.

```sh
python -m budget_app recurring add -day 31 -type income -category allowance -amount 50000 -memo "한 달 용돈"
python -m budget_app recurring list
python -m budget_app recurring generate --month 2024-02
python -m budget_app list
```

- 첫 줄을 `python -m budget_app recurring add`까지만 쓰면 질문을 하나씩 받아요.
- `list`로 규칙을 확인하고 `generate`로 그달의 모든 규칙을 실제 기록으로 만들어요. 프로그램을 꺼 둔 동안 저절로 실행되지는 않아요.
- 해당 날짜가 없으면 그달 마지막 날에 적어요. 위 예시에서는 2024년 2월 29일에 5만 원이 들어와요.
- 같은 달에 다시 실행하면 이미 만든 기록은 건너뛰어요. 금액을 고쳐도 유지돼요. 기록을 지웠다면 다시 만들어져요.
- 반복을 끝내려면 `python -m budget_app recurring remove -id R-예시`에서 번호를 실제 규칙 번호로 바꾸세요. 이미 적힌 거래는 남아요. 규칙이 쓰고 있는 분류도 지울 수 없어요.

## 복사본 만들기

```sh
python -m budget_app backup
```

`backups` 폴더에 날짜와 시간을 붙인 ZIP 파일을 만들어요. 저장 파일 네 개를 묶고 다시 읽어 볼 수 있는지 검사해요. 다른 위치에 보관하려면 명령 뒤에 `-out-dir 복사본`처럼 폴더 이름을 붙이세요.

복사본을 확인하려면 새 폴더 `restored`에 압축을 풀어요. 그 안에 JSONL 파일 네 개가 보이면 아래 명령으로 내용을 살펴볼 수 있어요. 원래 기입장은 그대로 남아요.

```sh
python -m budget_app -data-dir restored list
```

## 표와 안전한 저장

목록과 검색 화면은 한글과 영문 글자의 너비를 계산해서 금액과 날짜를 맞춰요. 기록이 많으면 100건마다 표 제목을 다시 보여 줘요.

수정이나 삭제는 같은 폴더의 임시 파일에 먼저 적어요. 모든 기록을 검사하고 새 파일을 다 쓴 뒤에만 원래 파일을 바꿔요. 한 기입장은 한 번에 한 창에서 변경하세요.
