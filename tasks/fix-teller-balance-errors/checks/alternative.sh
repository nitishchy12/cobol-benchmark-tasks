#!/usr/bin/env bash
# Second correct fix with a different design: the amount is parsed one
# character at a time by its own subprogram (no NUMVAL), and Operations ends
# the run itself when input ends at an amount prompt.
set -euo pipefail
cd /app

cat > src/cobol/main.cob <<'EOF'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MainProgram.

       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  USER-CHOICE       PIC 9 VALUE 0.
       01  CONTINUE-FLAG     PIC X(3) VALUE 'YES'.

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
               MOVE 0 TO USER-CHOICE
               ACCEPT USER-CHOICE
                   ON EXCEPTION
                       MOVE 4 TO USER-CHOICE
               END-ACCEPT

               EVALUATE USER-CHOICE
                   WHEN 1
                       CALL 'Operations' USING 'TOTAL '
                   WHEN 2
                       CALL 'Operations' USING 'CREDIT'
                   WHEN 3
                       CALL 'Operations' USING 'DEBIT '
                   WHEN 4
                       MOVE 'NO' TO CONTINUE-FLAG
                   WHEN OTHER
                       DISPLAY "Invalid choice, please select 1-4."
               END-EVALUATE
           END-PERFORM
           DISPLAY "Exiting the program. Goodbye!"
           STOP RUN.
EOF

cat > src/cobol/operations.cob <<'EOF'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. Operations.

       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 OPERATION-TYPE     PIC X(6).
       01 AMOUNT-LINE        PIC X(32).
       01 AMOUNT             PIC 9(15)V99.
       01 AMOUNT-VALID       PIC X.
       01 FINAL-BALANCE      PIC 9(6)V99 VALUE 1000.00.
       01 BALANCE-LIMIT      PIC 9(6)V99 VALUE 999999.99.

       LINKAGE SECTION.
       01 PASSED-OPERATION   PIC X(6).

       PROCEDURE DIVISION USING PASSED-OPERATION.
           MOVE PASSED-OPERATION TO OPERATION-TYPE

           EVALUATE OPERATION-TYPE
           WHEN 'TOTAL '
               CALL 'DataProgram' USING 'READ', FINAL-BALANCE
               DISPLAY "Current balance: " FINAL-BALANCE

           WHEN 'CREDIT'
               DISPLAY "Enter credit amount: "
               PERFORM GET-AMOUNT
               CALL 'DataProgram' USING 'READ', FINAL-BALANCE
               EVALUATE TRUE
                   WHEN AMOUNT-VALID NOT = 'Y'
                       DISPLAY "Invalid amount."
                   WHEN AMOUNT > BALANCE-LIMIT - FINAL-BALANCE
                       DISPLAY
                           "Credit rejected: balance limit exceeded."
                   WHEN OTHER
                       ADD AMOUNT TO FINAL-BALANCE
                       CALL 'DataProgram' USING 'WRITE', FINAL-BALANCE
                       DISPLAY "Amount credited. New balance: "
                           FINAL-BALANCE
               END-EVALUATE

           WHEN 'DEBIT '
               DISPLAY "Enter debit amount: "
               PERFORM GET-AMOUNT
               CALL 'DataProgram' USING 'READ', FINAL-BALANCE
               EVALUATE TRUE
                   WHEN AMOUNT-VALID NOT = 'Y'
                       DISPLAY "Invalid amount."
                   WHEN AMOUNT > FINAL-BALANCE
                       DISPLAY "Insufficient funds for this debit."
                   WHEN OTHER
                       SUBTRACT AMOUNT FROM FINAL-BALANCE
                       CALL 'DataProgram' USING 'WRITE', FINAL-BALANCE
                       DISPLAY "Amount debited. New balance: "
                           FINAL-BALANCE
               END-EVALUATE
           END-EVALUATE
           GOBACK.

      * End of input at an amount prompt ends the whole run; the
      * operation is not applied.
       GET-AMOUNT.
           MOVE SPACES TO AMOUNT-LINE
           ACCEPT AMOUNT-LINE
               ON EXCEPTION
                   DISPLAY "Exiting the program. Goodbye!"
                   STOP RUN
           END-ACCEPT
           CALL 'ParseAmount' USING AMOUNT-LINE, AMOUNT, AMOUNT-VALID.

       END PROGRAM Operations.

      * Parses an amount line: digits, then optionally a dot and one or
      * two digits, then only spaces. Valid values are 0.01 - 999999.99.
       IDENTIFICATION DIVISION.
       PROGRAM-ID. ParseAmount.

       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 CHAR-POS           PIC 99.
       01 TEXT-END           PIC 99.
       01 CUR-CHAR           PIC X.
       01 DIGIT              PIC 9.
       01 INT-DIGITS         PIC 99.
       01 FRAC-DIGITS        PIC 99.
       01 SEEN-DOT           PIC X.

       LINKAGE SECTION.
       01 RAW-TEXT           PIC X(32).
       01 PARSED-VALUE       PIC 9(15)V99.
       01 PARSE-OK           PIC X.

       PROCEDURE DIVISION USING RAW-TEXT, PARSED-VALUE, PARSE-OK.
           MOVE 'N' TO PARSE-OK
           MOVE 0 TO PARSED-VALUE INT-DIGITS FRAC-DIGITS TEXT-END
           MOVE 'N' TO SEEN-DOT

           PERFORM VARYING CHAR-POS FROM 32 BY -1
                   UNTIL CHAR-POS = 0 OR TEXT-END > 0
               IF RAW-TEXT(CHAR-POS:1) NOT = SPACE
                   MOVE CHAR-POS TO TEXT-END
               END-IF
           END-PERFORM

           PERFORM VARYING CHAR-POS FROM 1 BY 1
                   UNTIL CHAR-POS > TEXT-END
               MOVE RAW-TEXT(CHAR-POS:1) TO CUR-CHAR
               EVALUATE TRUE
                   WHEN CUR-CHAR >= '0' AND CUR-CHAR <= '9'
                       MOVE CUR-CHAR TO DIGIT
                       IF SEEN-DOT = 'N'
                           ADD 1 TO INT-DIGITS
                           IF INT-DIGITS > 15
                               GOBACK
                           END-IF
                           COMPUTE PARSED-VALUE =
                               PARSED-VALUE * 10 + DIGIT
                       ELSE
                           ADD 1 TO FRAC-DIGITS
                           EVALUATE FRAC-DIGITS
                               WHEN 1
                                   COMPUTE PARSED-VALUE =
                                       PARSED-VALUE + DIGIT / 10
                               WHEN 2
                                   COMPUTE PARSED-VALUE =
                                       PARSED-VALUE + DIGIT / 100
                               WHEN OTHER
                                   GOBACK
                           END-EVALUATE
                       END-IF
                   WHEN CUR-CHAR = '.' AND SEEN-DOT = 'N'
                        AND INT-DIGITS > 0
                       MOVE 'Y' TO SEEN-DOT
                   WHEN OTHER
                       GOBACK
               END-EVALUATE
           END-PERFORM

           IF INT-DIGITS = 0
               GOBACK
           END-IF
           IF SEEN-DOT = 'Y' AND FRAC-DIGITS = 0
               GOBACK
           END-IF
           IF PARSED-VALUE > 0 AND PARSED-VALUE <= 999999.99
               MOVE 'Y' TO PARSE-OK
           END-IF
           GOBACK.

       END PROGRAM ParseAmount.
EOF

./build.sh
