#!/usr/bin/env bash
# Reference solution. DataProgram becomes the single owner of the balance: it
# loads the account file on first use and rewrites it on every WRITE.
# Operations passed 'READ' and 'WRITE' as 4- and 5-byte literals into a
# PIC X(6) parameter, so DataProgram never matched either one and the balance
# only lived in Operations. The calls now pass 6-byte literals.
set -euo pipefail
cd /app

cat > src/cobol/operations.cob <<'EOF'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. Operations.

       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 OPERATION-TYPE     PIC X(6).
       01 AMOUNT             PIC 9(6)V99.
       01 FINAL-BALANCE      PIC 9(6)V99 VALUE 1000.00.

       LINKAGE SECTION.
       01 PASSED-OPERATION   PIC X(6).

       PROCEDURE DIVISION USING PASSED-OPERATION.
           MOVE PASSED-OPERATION TO OPERATION-TYPE

      *    DataProgram reads its operation as PIC X(6), so the literals
      *    must be padded to six characters.
           IF OPERATION-TYPE = 'TOTAL '
               CALL 'DataProgram' USING 'READ  ', FINAL-BALANCE
               DISPLAY "Current balance: " FINAL-BALANCE

           ELSE IF OPERATION-TYPE = 'CREDIT'
               DISPLAY "Enter credit amount: "
               ACCEPT AMOUNT
               CALL 'DataProgram' USING 'READ  ', FINAL-BALANCE
               ADD AMOUNT TO FINAL-BALANCE
               CALL 'DataProgram' USING 'WRITE ', FINAL-BALANCE
               DISPLAY "Amount credited. New balance: " FINAL-BALANCE

           ELSE IF OPERATION-TYPE = 'DEBIT '
               DISPLAY "Enter debit amount: "
               ACCEPT AMOUNT
               CALL 'DataProgram' USING 'READ  ', FINAL-BALANCE
               IF FINAL-BALANCE >= AMOUNT
                   SUBTRACT AMOUNT FROM FINAL-BALANCE
                   CALL 'DataProgram' USING 'WRITE ', FINAL-BALANCE
                   DISPLAY "Amount debited. New balance: " FINAL-BALANCE
               ELSE
                   DISPLAY "Insufficient funds for this debit."
               END-IF
           END-IF
           GOBACK.
EOF

cat > src/cobol/data.cob <<'EOF'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. DataProgram.

       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT BALANCE-FILE ASSIGN TO DYNAMIC BALANCE-PATH
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS BALANCE-STATUS.

       DATA DIVISION.
       FILE SECTION.
       FD  BALANCE-FILE.
       01  BALANCE-RECORD     PIC 9(6).99.

       WORKING-STORAGE SECTION.
       01  STORAGE-BALANCE    PIC 9(6)V99 VALUE 1000.00.
       01  OPERATION-TYPE     PIC X(6).
       01  BALANCE-PATH       PIC X(1024) VALUE SPACES.
       01  BALANCE-STATUS     PIC XX.
       01  LOADED-FLAG        PIC X VALUE 'N'.

       LINKAGE SECTION.
       01  PASSED-OPERATION   PIC X(6).
       01  BALANCE            PIC 9(6)V99.

       PROCEDURE DIVISION USING PASSED-OPERATION BALANCE.
       MAIN-PARA.
           MOVE PASSED-OPERATION TO OPERATION-TYPE
           IF LOADED-FLAG = 'N'
               PERFORM LOAD-BALANCE
           END-IF

           EVALUATE OPERATION-TYPE
               WHEN 'READ'
                   MOVE STORAGE-BALANCE TO BALANCE
               WHEN 'WRITE'
                   MOVE BALANCE TO STORAGE-BALANCE
                   PERFORM SAVE-BALANCE
           END-EVALUATE
           GOBACK.

       LOAD-BALANCE.
           MOVE 'Y' TO LOADED-FLAG
           ACCEPT BALANCE-PATH FROM ENVIRONMENT "ACCOUNT_FILE"
           IF BALANCE-PATH = SPACES
               MOVE "balance.dat" TO BALANCE-PATH
           END-IF

      *    A missing file (status 35) keeps the 1000.00 default.
           OPEN INPUT BALANCE-FILE
           IF BALANCE-STATUS = "00"
               READ BALANCE-FILE
               IF BALANCE-STATUS = "00"
      *            The record is numeric-edited (9(6).99), so this
      *            MOVE de-edits it. A 9(6)V99 record would misread it.
                   MOVE BALANCE-RECORD TO STORAGE-BALANCE
               END-IF
               CLOSE BALANCE-FILE
           END-IF.

       SAVE-BALANCE.
           OPEN OUTPUT BALANCE-FILE
           IF BALANCE-STATUS = "00"
               MOVE STORAGE-BALANCE TO BALANCE-RECORD
               WRITE BALANCE-RECORD
               CLOSE BALANCE-FILE
           ELSE
               DISPLAY "Cannot write " FUNCTION TRIM(BALANCE-PATH)
                   ", file status " BALANCE-STATUS UPON SYSERR
           END-IF.
EOF
