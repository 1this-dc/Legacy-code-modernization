       IDENTIFICATION DIVISION.
       PROGRAM-ID. CONTROLFLOW.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-INT                     PIC S9(9)V99 COMP-3.
       01  WS-CLASS                   PIC S9(9)V99 COMP-3.
       01  WS-DEFAULT                 PIC S9(9)V99 COMP-3.
       01  WS-RECORD                  PIC S9(3)V99 COMP-3.
       01  WS-RATE                    PIC S9(3)V9(6) COMP-3 VALUE 0.0525.
       01  WS-EOF-SWITCH              PIC X VALUE 'N'.
           88  END-OF-FILE            VALUE 'Y'.
       PROCEDURE DIVISION.
       MAIN-PARA.
           MOVE 1000 TO WS-CLASS
           MOVE 0.0525 TO WS-RATE
           IF WS-CLASS > 500
               COMPUTE WS-INT = WS-CLASS * WS-RATE
           ELSE
               MOVE 0 TO WS-INT
           END-IF
           EVALUATE WS-INT
               WHEN 0 MOVE 1 TO WS-DEFAULT
               WHEN OTHER MOVE 2 TO WS-DEFAULT
           END-EVALUATE
           PERFORM CALC-PARA THRU CALC-EXIT
           READ ACCOUNT-FILE
               AT END SET END-OF-FILE TO TRUE
               NOT AT END PERFORM CALC-PARA
           END-READ
           WRITE OUT-FILE
           CALL 'SUBPGM' USING WS-INT WS-DEFAULT
           COMPUTE WS-RECORD = WS-INT / 2
           END-COMPUTE
           STOP RUN.
       CALC-PARA.
           COMPUTE WS-INT = WS-INT / 2
           END-COMPUTE.
       CALC-EXIT.
           MOVE WS-INT TO WS-RECORD.
