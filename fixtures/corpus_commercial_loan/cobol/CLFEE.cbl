       IDENTIFICATION DIVISION.
       PROGRAM-ID. CLFEE.
       DATA DIVISION.
       LINKAGE SECTION.
       COPY CFLAGS.
       COPY CLOAN.
       01  CL-FEE                     PIC S9(9)V99 COMP-3.
       PROCEDURE DIVISION USING CL-PRINCIPAL CL-LOAN-TYPE CL-FEE.
       MAIN-PARA.
           EVALUATE TRUE
               WHEN CL-PRINCIPAL > 250000
                   MOVE 2500.00 TO CL-FEE
               WHEN CL-SBA
                   MOVE 500.00 TO CL-FEE
               WHEN OTHER
                   COMPUTE CL-FEE ROUNDED = CL-PRINCIPAL * 0.5 / 100
           END-EVALUATE
           EXIT PROGRAM.
