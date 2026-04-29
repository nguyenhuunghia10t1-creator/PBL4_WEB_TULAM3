Search all Python files in backend/ for P_total and E_total calculations.
Verify they use exactly:
  P_total = SDM_P_Total + INV4_Pac
  E_total = SDM_E_Total + INV4_Energy
Flag any code that adds INV1_Pac, INV2_Pac, or INV3_Pac to P_total.