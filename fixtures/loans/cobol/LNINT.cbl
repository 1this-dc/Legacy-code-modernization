       IDENTIFICATION DIVISION.
       PROGRAM-ID. LNINT.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-INTEREST                PIC S9(9)V99 COMP-3.
       LINKAGE SECTION.
       01  WS-PRINCIPAL               PIC S9(9)V99 COMP-3.
       01  WS-RATE                    PIC S9(3)V9(2) COMP-3.
       01  WS-MONTHS                  PIC 9(2).
       PROCEDURE DIVISION.
       CALC-INTEREST.
           COMPUTE WS-INTEREST ROUNDED =
               WS-PRINCIPAL * WS-RATE * WS-MONTHS / 1200
           EXIT PROGRAM.
