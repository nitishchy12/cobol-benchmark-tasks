#!/usr/bin/env bash
# Reference fix: read the amount as text and validate it, check the balance
# limit on credits, and stop cleanly when input ends.
set -euo pipefail
cd /app

cat > src/cobol/main.cob <<'EOF'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MainProgram.

       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  USER-CHOICE       PIC 9 VALUE 0.
       01  CONTINUE-FLAG     PIC X(3) VALUE 'YES'.
       01  INPUT-ENDED       PIC X VALUE 'N'.

       PROCEDURE DIVISION.
       MAIN-LOGIC.
           PERFORM UNTIL CONTINUE-FLAG = 'NO'
               DISPLAY "--------------------------------"
               DISPLAY "Account Management System"
               DISPLAY "1. View Balance"
               DISPLAY "2. Credit Account"
               DISPLAY "3. Debit Account"
               DISPLAY "4. Exit"
               DISPLAY "--------------------------------"
               DISPLAY "Enter your choice (1-4): "
               ACCEPT USER-CHOICE
                   ON EXCEPTION
                       MOVE 'Y' TO INPUT-ENDED
                   NOT ON EXCEPTION
                       PERFORM HANDLE-CHOICE
               END-ACCEPT
               IF INPUT-ENDED = 'Y'
                   MOVE 'NO' TO CONTINUE-FLAG
               END-IF
           END-PERFORM
           DISPLAY "Exiting the program. Goodbye!"
           STOP RUN.

       HANDLE-CHOICE.
           EVALUATE USER-CHOICE
               WHEN 1
                   CALL 'Operations' USING 'TOTAL ', INPUT-ENDED
               WHEN 2
                   CALL 'Operations' USING 'CREDIT', INPUT-ENDED
               WHEN 3
                   CALL 'Operations' USING 'DEBIT ', INPUT-ENDED
               WHEN 4
                   MOVE 'NO' TO CONTINUE-FLAG
               WHEN OTHER
                   DISPLAY "Invalid choice, please select 1-4."
           END-EVALUATE.
EOF

cat > src/cobol/operations.cob <<'EOF'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. Operations.

       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 OPERATION-TYPE     PIC X(6).
       01 AMOUNT             PIC 9(6)V99.
       01 FINAL-BALANCE      PIC 9(6)V99 VALUE 1000.00.
       01 NEW-BALANCE        PIC 9(7)V99.
       01 MAX-BALANCE        PIC 9(6)V99 VALUE 999999.99.
      * The amount is read as text so it can be checked before use.
       01 AMOUNT-TEXT        PIC X(20).
       01 AMOUNT-VALUE       PIC 9(15)V99.
       01 AMOUNT-OK          PIC X.
       01 TEXT-LEN           PIC 99.
       01 INT-LEN            PIC 99.
       01 FRAC-LEN           PIC 99.
       01 DOT-COUNT          PIC 99.

       LINKAGE SECTION.
       01 PASSED-OPERATION   PIC X(6).
       01 INPUT-ENDED        PIC X.

       PROCEDURE DIVISION USING PASSED-OPERATION INPUT-ENDED.
       MAIN-PARA.
           MOVE PASSED-OPERATION TO OPERATION-TYPE

           EVALUATE OPERATION-TYPE
               WHEN 'TOTAL '
                   CALL 'DataProgram' USING 'READ', FINAL-BALANCE
                   DISPLAY "Current balance: " FINAL-BALANCE
               WHEN 'CREDIT'
                   DISPLAY "Enter credit amount: "
                   PERFORM READ-AMOUNT
                   IF INPUT-ENDED = 'N'
                       PERFORM CREDIT-ACCOUNT
                   END-IF
               WHEN 'DEBIT '
                   DISPLAY "Enter debit amount: "
                   PERFORM READ-AMOUNT
                   IF INPUT-ENDED = 'N'
                       PERFORM DEBIT-ACCOUNT
                   END-IF
           END-EVALUATE
           GOBACK.

       READ-AMOUNT.
           MOVE 'N' TO AMOUNT-OK
           MOVE SPACES TO AMOUNT-TEXT
           ACCEPT AMOUNT-TEXT
               ON EXCEPTION
                   MOVE 'Y' TO INPUT-ENDED
               NOT ON EXCEPTION
                   PERFORM VALIDATE-AMOUNT
           END-ACCEPT.

      * Valid: digits, optionally a dot and one or two digits, then
      * only trailing spaces. The value must be in 0.01 - 999999.99.
       VALIDATE-AMOUNT.
           IF AMOUNT-TEXT = SPACES
               EXIT PARAGRAPH
           END-IF
           MOVE FUNCTION LENGTH(FUNCTION TRIM(AMOUNT-TEXT TRAILING))
               TO TEXT-LEN
           MOVE 0 TO DOT-COUNT
           INSPECT AMOUNT-TEXT TALLYING DOT-COUNT FOR ALL '.'
           EVALUATE DOT-COUNT
               WHEN 0
                   MOVE TEXT-LEN TO INT-LEN
                   MOVE 0 TO FRAC-LEN
               WHEN 1
                   MOVE 0 TO INT-LEN
                   INSPECT AMOUNT-TEXT TALLYING INT-LEN
                       FOR CHARACTERS BEFORE INITIAL '.'
                   COMPUTE FRAC-LEN = TEXT-LEN - INT-LEN - 1
                   IF FRAC-LEN < 1 OR FRAC-LEN > 2
                       EXIT PARAGRAPH
                   END-IF
                   IF AMOUNT-TEXT(INT-LEN + 2:FRAC-LEN) IS NOT NUMERIC
                       EXIT PARAGRAPH
                   END-IF
               WHEN OTHER
                   EXIT PARAGRAPH
           END-EVALUATE
           IF INT-LEN = 0
               EXIT PARAGRAPH
           END-IF
           IF AMOUNT-TEXT(1:INT-LEN) IS NOT NUMERIC
               EXIT PARAGRAPH
           END-IF
           COMPUTE AMOUNT-VALUE =
               FUNCTION NUMVAL(AMOUNT-TEXT(1:TEXT-LEN))
           IF AMOUNT-VALUE > 0 AND AMOUNT-VALUE <= MAX-BALANCE
               MOVE AMOUNT-VALUE TO AMOUNT
               MOVE 'Y' TO AMOUNT-OK
           END-IF.

       CREDIT-ACCOUNT.
           IF AMOUNT-OK = 'N'
               DISPLAY "Invalid amount."
               EXIT PARAGRAPH
           END-IF
           CALL 'DataProgram' USING 'READ', FINAL-BALANCE
           COMPUTE NEW-BALANCE = FINAL-BALANCE + AMOUNT
           IF NEW-BALANCE > MAX-BALANCE
               DISPLAY "Credit rejected: balance limit exceeded."
           ELSE
               MOVE NEW-BALANCE TO FINAL-BALANCE
               CALL 'DataProgram' USING 'WRITE', FINAL-BALANCE
               DISPLAY "Amount credited. New balance: " FINAL-BALANCE
           END-IF.

       DEBIT-ACCOUNT.
           IF AMOUNT-OK = 'N'
               DISPLAY "Invalid amount."
               EXIT PARAGRAPH
           END-IF
           CALL 'DataProgram' USING 'READ', FINAL-BALANCE
           IF FINAL-BALANCE >= AMOUNT
               SUBTRACT AMOUNT FROM FINAL-BALANCE
               CALL 'DataProgram' USING 'WRITE', FINAL-BALANCE
               DISPLAY "Amount debited. New balance: " FINAL-BALANCE
           ELSE
               DISPLAY "Insufficient funds for this debit."
           END-IF.
EOF

./build.sh
