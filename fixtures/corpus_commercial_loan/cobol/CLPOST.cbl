       IDENTIFICATION DIVISION.
       PROGRAM-ID. CLPOST.
       DATA DIVISION.
       LINKAGE SECTION.
       COPY CLOAN.
       COPY CFLAGS.
       01  CL-INTEREST                PIC S9(9)V99 COMP-3.
       01  CL-FEE                     PIC S9(9)V99 COMP-3.
       01  CL-BALANCE                 PIC S9(9)V99 COMP-3.
       PROCEDURE DIVISION USING CL-PRINCIPAL CL-INTEREST CL-FEE
           CL-PAYMENT CL-BALANCE CL-PAID-FLAG.
       MAIN-PARA.
           COMPUTE CL-BALANCE =
               CL-PRINCIPAL + CL-INTEREST + CL-FEE - CL-PAYMENT
           IF CL-BALANCE <= 0
               SET CL-PAID TO TRUE
           ELSE
               SET CL-OPEN TO TRUE
           END-IF
           EXIT PROGRAM.
