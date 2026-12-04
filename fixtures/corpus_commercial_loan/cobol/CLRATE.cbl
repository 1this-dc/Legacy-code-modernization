       IDENTIFICATION DIVISION.
       PROGRAM-ID. CLRATE.
       DATA DIVISION.
       LINKAGE SECTION.
       COPY CFLAGS.
       COPY CLOAN.
       01  CL-SPREAD                  PIC S9(3)V9(2) COMP-3.
       PROCEDURE DIVISION USING CL-LOAN-TYPE CL-RISK-BAND
           CL-PRINCIPAL CL-SPREAD.
       MAIN-PARA.
           EVALUATE TRUE
               WHEN CL-PRINCIPAL > 500000 AND CL-COMMERCIAL
                   MOVE 1.50 TO CL-SPREAD
               WHEN CL-HIGH-RISK
                   MOVE 2.25 TO CL-SPREAD
               WHEN CL-SBA
                   MOVE 0.75 TO CL-SPREAD
               WHEN OTHER
                   MOVE 1.00 TO CL-SPREAD
           END-EVALUATE
           EXIT PROGRAM.
