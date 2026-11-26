#!/usr/bin/env bash
# Alternative solution: Operations owns the balance and does the file I/O
# itself. The record is read as text and converted with FUNCTION NUMVAL, and
# the DataProgram calls (which never matched their 4/5-byte literals) are
# dropped. data.cob is left as it is.
set -euo pipefail
cd /app

cat > src/cobol/operations.cob <<'EOF'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. Operations.

       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT ACCOUNT-FILE ASSIGN TO DYNAMIC ACCOUNT-PATH
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS ACCOUNT-STATUS.

       DATA DIVISION.
       FILE SECTION.
       FD  ACCOUNT-FILE.
       01  ACCOUNT-LINE      PIC X(9).

       WORKING-STORAGE SECTION.
       01 OPERATION-TYPE     PIC X(6).
       01 AMOUNT             PIC 9(6)V99.
       01 FINAL-BALANCE      PIC 9(6)V99 VALUE 1000.00.
       01 BALANCE-TEXT       PIC 9(6).99.
       01 ACCOUNT-PATH       PIC X(1024).
       01 ACCOUNT-STATUS     PIC XX.
       01 FIRST-CALL         PIC X VALUE 'Y'.

       LINKAGE SECTION.
       01 PASSED-OPERATION   PIC X(6).

       PROCEDURE DIVISION USING PASSED-OPERATION.
       MAIN-PARA.
           MOVE PASSED-OPERATION TO OPERATION-TYPE
           IF FIRST-CALL = 'Y'
               MOVE 'N' TO FIRST-CALL
               PERFORM LOAD-BALANCE
           END-IF

           EVALUATE OPERATION-TYPE
               WHEN 'TOTAL '
                   DISPLAY "Current balance: " FINAL-BALANCE
               WHEN 'CREDIT'
                   DISPLAY "Enter credit amount: "
                   ACCEPT AMOUNT
                   ADD AMOUNT TO FINAL-BALANCE
                   PERFORM SAVE-BALANCE
                   DISPLAY "Amount credited. New balance: "
                       FINAL-BALANCE
               WHEN 'DEBIT '
                   DISPLAY "Enter debit amount: "
                   ACCEPT AMOUNT
                   IF FINAL-BALANCE >= AMOUNT
                       SUBTRACT AMOUNT FROM FINAL-BALANCE
                       PERFORM SAVE-BALANCE
                       DISPLAY "Amount debited. New balance: "
                           FINAL-BALANCE
                   ELSE
                       DISPLAY "Insufficient funds for this debit."
                   END-IF
           END-EVALUATE
           GOBACK.

       LOAD-BALANCE.
           MOVE SPACES TO ACCOUNT-PATH
           DISPLAY "ACCOUNT_FILE" UPON ENVIRONMENT-NAME
           ACCEPT ACCOUNT-PATH FROM ENVIRONMENT-VALUE
           IF ACCOUNT-PATH = SPACES
               MOVE "balance.dat" TO ACCOUNT-PATH
           END-IF

           OPEN INPUT ACCOUNT-FILE
           IF ACCOUNT-STATUS = "00"
               READ ACCOUNT-FILE
                   NOT AT END
                       COMPUTE FINAL-BALANCE =
                           FUNCTION NUMVAL(ACCOUNT-LINE)
               END-READ
               CLOSE ACCOUNT-FILE
           END-IF.

       SAVE-BALANCE.
           MOVE FINAL-BALANCE TO BALANCE-TEXT
           OPEN OUTPUT ACCOUNT-FILE
           IF ACCOUNT-STATUS = "00"
               WRITE ACCOUNT-LINE FROM BALANCE-TEXT
               CLOSE ACCOUNT-FILE
           END-IF.
EOF
