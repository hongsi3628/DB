# 텔레그램 봇 설정 (최초 1회)

1. 텔레그램에서 **@BotFather** 검색 → 대화 시작 → `/newbot` 입력
2. 봇 이름과 사용자명(`..._bot`으로 끝나야 함)을 정하면 **토큰**을 줍니다
   (예: `123456789:AAH...`). 이 토큰은 비밀번호처럼 다루세요.
3. 프로젝트 루트의 `.env` 파일에 추가:
   ```
   TELEGRAM_BOT_TOKEN=123456789:AAH...
   ```
4. 텔레그램에서 방금 만든 봇을 찾아 **/start** 를 보냅니다.
   (봇은 먼저 말을 건 사람에게만 메시지를 보낼 수 있습니다.)
5. chat_id 확인:
   ```
   python .claude/skills/it-news-telegram/scripts/get_chat_id.py
   ```
   출력된 `chat_id=...` 값을 `.env`에 추가:
   ```
   TELEGRAM_CHAT_ID=987654321
   ```
6. 테스트:
   ```
   python .claude/skills/it-news-telegram/scripts/send_telegram.py --text "테스트"
   ```

`.env`는 `.gitignore`에 들어 있어야 합니다(토큰이 git에 올라가지 않도록).

**`.env`는 UTF-8로 저장하세요.** 메모장이나 VS Code에서 편집하면 됩니다.
Windows PowerShell 5.1에서 `echo ... > .env`나 `Out-File`로 만들면 UTF-16으로 저장돼
스크립트가 읽지 못합니다. 설정 확인은 다음 명령으로 할 수 있습니다(값은 출력되지 않음):
```
python .claude/skills/it-news-telegram/scripts/send_telegram.py --check
```
