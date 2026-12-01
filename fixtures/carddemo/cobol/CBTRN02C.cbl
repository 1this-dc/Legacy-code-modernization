       IDENTIFICATION DIVISION.
       PROGRAM-ID. CBTRN02C.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-TRAN-ID                 PIC X(16).
       01  WS-ACCT-ID                 PIC 9(11).
       01  WS-TRAN-AMT                PIC S9(9)V99 COMP-3.
       01  WS-BALANCE                 PIC S9(9)V99 COMP-3.
       PROCEDURE DIVISION.
       MAIN-PARA.
           MOVE 'T000000000000001' TO WS-TRAN-ID
           MOVE 12345678901 TO WS-ACCT-ID
           MOVE 250.75 TO WS-TRAN-AMT
           EXEC SQL
               SELECT ACCT_CURR_BAL
               INTO :WS-BALANCE
               FROM ACCT
               WHERE ACCT_ID = :WS-ACCT-ID
           END-EXEC
           COMPUTE WS-BALANCE = WS-BALANCE + WS-TRAN-AMT
           EXEC SQL
               UPDATE ACCT
               SET ACCT_CURR_BAL = :WS-BALANCE
               WHERE ACCT_ID = :WS-ACCT-ID
           END-EXEC
           STOP RUN.
