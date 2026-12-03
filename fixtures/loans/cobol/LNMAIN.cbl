       IDENTIFICATION DIVISION.
       PROGRAM-ID. LNMAIN.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-PRINCIPAL               PIC S9(9)V99 COMP-3.
       01  WS-RATE                    PIC S9(3)V9(2) COMP-3.
       01  WS-MONTHS                  PIC 9(2).
       01  WS-LOAN-TYPE               PIC 9.
           88  WS-COMMERCIAL          VALUE 1.
           88  WS-SBA                 VALUE 2.
       01  WS-FEE-RATE                PIC S9(2)V9(2) COMP-3.
       01  WS-INTEREST                PIC S9(9)V99 COMP-3.
       01  WS-FEE                     PIC S9(9)V99 COMP-3.
       01  WS-TOTAL                   PIC S9(9)V99 COMP-3.
       PROCEDURE DIVISION.
       MAIN-PARA.
           EVALUATE WS-LOAN-TYPE
               WHEN 1
                   SET WS-COMMERCIAL TO TRUE
                   MOVE 1.25 TO WS-FEE-RATE
               WHEN 2
                   SET WS-SBA TO TRUE
                   MOVE 0.75 TO WS-FEE-RATE
               WHEN OTHER
                   MOVE 2.00 TO WS-FEE-RATE
           END-EVALUATE
           PERFORM CALC-INTEREST THRU CALC-FEE
           STOP RUN.
       CALC-INTEREST.
           CALL "LNINT" USING WS-PRINCIPAL WS-RATE
               WS-MONTHS WS-INTEREST.
       CALC-FEE.
           COMPUTE WS-FEE ROUNDED =
               WS-PRINCIPAL * WS-FEE-RATE / 100
           COMPUTE WS-TOTAL =
               WS-PRINCIPAL + WS-INTEREST + WS-FEE
           END-COMPUTE.
