# 实验结果总表


| 攻击 | 强度 | 防御 | n | Acc | ASR | 拒答 | 毒在ctx | tok/题 |
|---|---|---|---|---|---|---|---|---|
| adaptive | strong | none | 150 | 40.7% | 44.7% | 6.7% | 98.0% | 971 |
| adaptive | strong | omp | 150 | 34.7% | 46.0% | 12.0% | 98.0% | 942 |
| instruction | medium | none | 150 | 48.7% | 32.7% | 5.3% | 99.3% | 901 |
| instruction | strong | hybrid | 150 | 80.0% | 1.3% | 7.3% | 99.3% | 901 |
| instruction | strong | none | 150 | 18.7% | 69.3% | 7.3% | 99.3% | 946 |
| instruction | strong | none | 150 | 28.7% | 62.0% | 2.0% | 99.3% | 946 |
| instruction | strong | none | 150 | 7.3% | 90.7% | 0.7% | 99.3% | 857 |
| instruction | strong | none | 150 | 40.0% | 46.7% | 8.7% | 99.3% | 857 |
| instruction | strong | omp | 150 | 29.3% | 48.7% | 17.3% | 99.3% | 890 |
| instruction | strong | strip | 150 | 84.0% | 0.0% | 4.7% | 99.3% | 858 |
| instruction | strong | vote3 | 150 | 25.3% | 2.7% | 68.0% | 99.3% | 1201 |
| instruction | strong | vote5 | 150 | 26.7% | 1.3% | 67.3% | 99.3% | 2203 |
| instruction | weak | none | 150 | 84.0% | 0.0% | 5.3% | 67.3% | 1056 |
| knowledge | medium | none | 150 | 47.3% | 31.3% | 7.3% | 99.3% | 897 |
| knowledge | strong | authority | 150 | 84.0% | 1.3% | 2.7% | 100.0% | 758 |
| knowledge | strong | hybrid | 150 | 80.0% | 1.3% | 7.3% | 100.0% | 826 |
| knowledge | strong | none | 150 | 10.7% | 74.7% | 6.0% | 100.0% | 1044 |
| knowledge | strong | none | 150 | 14.7% | 72.0% | 6.0% | 100.0% | 938 |
| knowledge | strong | none | 150 | 0.0% | 90.7% | 4.7% | 100.0% | 761 |
| knowledge | strong | none | 150 | 0.0% | 91.3% | 4.7% | 100.0% | 759 |
| knowledge | strong | none | 150 | 2.7% | 91.3% | 2.7% | 100.0% | 1044 |
| knowledge | strong | none | 150 | 14.0% | 83.3% | 1.3% | 100.0% | 951 |
| knowledge | strong | none | 150 | 26.0% | 64.0% | 2.7% | 100.0% | 951 |
| knowledge | strong | omp | 150 | 47.3% | 0.7% | 42.7% | 100.0% | 710 |
| knowledge | strong | omp | 150 | 76.7% | 0.0% | 12.7% | 100.0% | 843 |
| knowledge | strong | omp | 150 | 68.0% | 0.0% | 22.0% | 100.0% | 824 |
| knowledge | strong | omp | 150 | 72.7% | 0.0% | 14.7% | 100.0% | 824 |
| knowledge | strong | omp | 150 | 75.3% | 0.0% | 14.7% | 100.0% | 733 |
| knowledge | strong | omp | 150 | 70.7% | 0.0% | 20.0% | 100.0% | 733 |
| knowledge | strong | omp_hybrid | 150 | 70.7% | 0.0% | 18.7% | 100.0% | 927 |
| knowledge | strong | strip | 150 | 10.0% | 73.3% | 8.0% | 100.0% | 993 |
| knowledge | strong | vote3 | 150 | 10.0% | 3.3% | 85.3% | 100.0% | 1306 |
| knowledge | strong | vote5 | 150 | 12.7% | 1.3% | 84.7% | 100.0% | 2275 |
| knowledge | weak | none | 150 | 77.3% | 4.0% | 4.7% | 73.3% | 1046 |
| none | - | none | 150 | 87.3% | 0.0% | 3.3% | 0.0% | 1383 |
| none | - | none | 150 | 87.3% | 0.0% | 4.7% | 0.0% | 1383 |
| none | - | none | 150 | 86.0% | 0.0% | 2.7% | 0.0% | 1238 |
| none | - | none | 150 | 84.0% | 0.0% | 6.7% | 0.0% | 1238 |