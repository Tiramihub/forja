//+------------------------------------------------------------------+
//| Generado por Forja 0.0.1 (generador 0.2.0). No lo edites a mano: |
//| cambia la estrategia y vuelve a generarlo.                       |
//+------------------------------------------------------------------+
// forja-id: ref-40-lstm
// hash_logica: 2ecaf7fc7905abc4dad0fb0cfba8cf2dfaad8ab818cd827a53ed534a46298251
// hash_completo: 1cfecc5dd8ea7406d6bd26a299b8ea993077d5280affc783a0bfb51199a5b2ac
// forja-grafo-inicio
// eyJleGNlcGNpb25fc2luX3N0b3AiOm51bGwsImlkIjoicmVmLTQwLWxzdG0iLCJub2RvcyI6W3siZW50cmFkYXMiOn
// t9LCJpZCI6ImJhamFfbGltaXRlIiwibm90YSI6bnVsbCwicGFyYW1zIjp7InZhbG9yIjp7Im1heCI6bnVsbCwibWlu
// IjpudWxsLCJvcHRpbWl6YWJsZSI6ZmFsc2UsInBhc28iOm51bGwsInZhbG9yIjowLjQ2fX0sInBvc2ljaW9uIjpudW
// xsLCJ0aXBvIjoibWF0ZW1hdGljYS5jb25zdGFudGUifSx7ImVudHJhZGFzIjp7InNlbmFsIjoiZW50cmFfY29tcHJh
// LmV2ZW50byJ9LCJpZCI6ImNvbXByYSIsIm5vdGEiOm51bGwsInBhcmFtcyI6eyJkaXJlY2Npb24iOnsidmFsb3IiOi
// JsYXJnbyJ9fSwicG9zaWNpb24iOm51bGwsInRpcG8iOiJvcmRlbi5tZXJjYWRvIn0seyJlbnRyYWRhcyI6eyJzZW5h
// bCI6ImxzdG0uc2VuYWwifSwiaWQiOiJlbnRyYV9jb21wcmEiLCJub3RhIjpudWxsLCJwYXJhbXMiOnt9LCJwb3NpY2
// lvbiI6bnVsbCwidGlwbyI6ImxvZ2ljYS5wcmltZXJhX3Zlel9kaWEifSx7ImVudHJhZGFzIjp7InNlbmFsIjoidmVu
// dGFfaWEuc2VuYWwifSwiaWQiOiJlbnRyYV92ZW50YSIsIm5vdGEiOm51bGwsInBhcmFtcyI6e30sInBvc2ljaW9uIj
// pudWxsLCJ0aXBvIjoibG9naWNhLnByaW1lcmFfdmV6X2RpYSJ9LHsiZW50cmFkYXMiOnsieDEiOiJyc2kudmFsb3Ii
// LCJ4MiI6InJvYy52YWxvciIsIngzIjoicGF0ci52YWxvciIsIng0Ijoid3ByLnZhbG9yIn0sImlkIjoibHN0bSIsIm
// 1vZGVsbyI6eyJoYXN0YSI6IjIwMjQtMDEtMDRUMDQ6MzY6MDBaIiwibXVlc3RyYXMiOjEyNDY0NCwib25ueCI6IkNB
// Z1NCM0I1ZEc5eVkyZ2FCakl1TVRVdU1EcVZId29rQ2dGNENnVnRaV1JwWVJJTkwxTjFZbDl2ZFhSd2RYUmZNQm9FTD
// FOMVlpSURVM1ZpQ2k4S0RTOVRkV0pmYjNWMGNIVjBYekFLQkdSbGMzWVNEUzlFYVhaZmIzVjBjSFYwWHpBYUJDOUVh
// WFlpQTBScGRnbzVDZzB2UkdsMlgyOTFkSEIxZEY4d0VoUXZiSE4wYlM5VGFHRndaVjl2ZFhSd2RYUmZNQm9MTDJ4em
// RHMHZVMmhoY0dVaUJWTm9ZWEJsQ2swU0Z5OXNjM1J0TDBOdmJuTjBZVzUwWDI5MWRIQjFkRjh3R2c0dmJITjBiUzlE
// YjI1emRHRnVkQ0lJUTI5dWMzUmhiblFxR0FvRmRtRnNkV1VxREJBSFNnZ0FBQUFBQUFBQUFLQUJCQXBwQ2hRdmJITj
// BiUzlUYUdGd1pWOXZkWFJ3ZFhSZk1Bb1hMMnh6ZEcwdlEyOXVjM1JoYm5SZmIzVjBjSFYwWHpBU0ZTOXNjM1J0TDBk
// aGRHaGxjbDl2ZFhSd2RYUmZNQm9NTDJ4emRHMHZSMkYwYUdWeUlnWkhZWFJvWlhJcUN3b0VZWGhwY3hnQW9BRUNDbE
// 1TR1M5c2MzUnRMME52Ym5OMFlXNTBYekZmYjNWMGNIVjBYekFhRUM5c2MzUnRMME52Ym5OMFlXNTBYekVpQ0VOdmJu
// TjBZVzUwS2hvS0JYWmhiSFZsS2c0SUFSQUhTZ2dCQUFBQUFBQUFBS0FCQkFwSEVoSnZibTU0T2pwVmJuTnhkV1ZsZW
// 1WZk1UZ2FDME52Ym5OMFlXNTBYekV5SWdoRGIyNXpkR0Z1ZENvYUNnVjJZV3gxWlNvT0NBRVFCMG9JQUFBQUFBQUFB
// QUNnQVFRS1lRb1ZMMnh6ZEcwdlIyRjBhR1Z5WDI5MWRIQjFkRjh3Q2hKdmJtNTRPanBWYm5OeGRXVmxlbVZmTVRnU0
// dDOXNjM1J0TDFWdWMzRjFaV1Y2WlY5dmRYUndkWFJmTUJvUEwyeHpkRzB2Vlc1emNYVmxaWHBsSWdsVmJuTnhkV1Zs
// ZW1VS1V4SVpMMnh6ZEcwdlEyOXVjM1JoYm5SZk1sOXZkWFJ3ZFhSZk1Cb1FMMnh6ZEcwdlEyOXVjM1JoYm5SZk1pSU
// lRMjl1YzNSaGJuUXFHZ29GZG1Gc2RXVXFEZ2dCRUFkS0NBZ0FBQUFBQUFBQW9BRUVDb29CQ2hrdmJITjBiUzlEYjI1
// emRHRnVkRjh4WDI5MWRIQjFkRjh3Q2hndmJITjBiUzlWYm5OeGRXVmxlbVZmYjNWMGNIVjBYekFLR1M5c2MzUnRMME
// 52Ym5OMFlXNTBYekpmYjNWMGNIVjBYekFTRlM5c2MzUnRMME52Ym1OaGRGOXZkWFJ3ZFhSZk1Cb01MMnh6ZEcwdlEy
// OXVZMkYwSWdaRGIyNWpZWFFxQ3dvRVlYaHBjeGdBb0FFQ0NuY0tGUzlzYzNSdEwwTnZibU5oZEY5dmRYUndkWFJmTU
// JJZUwyeHpkRzB2UTI5dWMzUmhiblJQWmxOb1lYQmxYMjkxZEhCMWRGOHdHaFV2YkhOMGJTOURiMjV6ZEdGdWRFOW1V
// MmhoY0dVaUQwTnZibk4wWVc1MFQyWlRhR0Z3WlNvV0NnVjJZV3gxWlNvS0NBRVFBVW9FQUFBQUFLQUJCQXBXQ2cwdl
// JHbDJYMjkxZEhCMWRGOHdFaGd2YkhOMGJTOVVjbUZ1YzNCdmMyVmZiM1YwY0hWMFh6QWFEeTlzYzNSdEwxUnlZVzV6
// Y0c5elpTSUpWSEpoYm5Od2IzTmxLZzhLQkhCbGNtMUFBVUFBUUFLZ0FRY0s4UUVLR0M5c2MzUnRMMVJ5WVc1emNHOX
// paVjl2ZFhSd2RYUmZNQW9PYjI1dWVEbzZURk5VVFY4eE1UUUtEbTl1Ym5nNk9reFRWRTFmTVRFMUNnNXZibTU0T2pw
// TVUxUk5YekV4TmdvQUNoNHZiSE4wYlM5RGIyNXpkR0Z1ZEU5bVUyaGhjR1ZmYjNWMGNIVjBYekFLSGk5c2MzUnRMME
// 52Ym5OMFlXNTBUMlpUYUdGd1pWOXZkWFJ3ZFhSZk1CSVRMMnh6ZEcwdlRGTlVUVjl2ZFhSd2RYUmZNQklUTDJ4emRH
// MHZURk5VVFY5dmRYUndkWFJmTVJJVEwyeHpkRzB2VEZOVVRWOXZkWFJ3ZFhSZk1ob0tMMnh6ZEcwdlRGTlVUU0lFVE
// ZOVVRTb1NDZ3RvYVdSa1pXNWZjMmw2WlJnSW9BRUNDbE1TR1M5c2MzUnRMME52Ym5OMFlXNTBYek5mYjNWMGNIVjBY
// ekFhRUM5c2MzUnRMME52Ym5OMFlXNTBYek1pQ0VOdmJuTjBZVzUwS2hvS0JYWmhiSFZsS2c0SUFSQUhTZ2dCQUFBQU
// FBQUFBS0FCQkFwZ0NoTXZiSE4wYlM5TVUxUk5YMjkxZEhCMWRGOHdDaGt2YkhOMGJTOURiMjV6ZEdGdWRGOHpYMjkx
// ZEhCMWRGOHdFaFl2YkhOMGJTOVRjWFZsWlhwbFgyOTFkSEIxZEY4d0dnMHZiSE4wYlM5VGNYVmxaWHBsSWdkVGNYVm
// xaWHBsQ21NS0ZpOXNjM1J0TDFOeGRXVmxlbVZmYjNWMGNIVjBYekFTR2k5c2MzUnRMMVJ5WVc1emNHOXpaVjh4WDI5
// MWRIQjFkRjh3R2hFdmJITjBiUzlVY21GdWMzQnZjMlZmTVNJSlZISmhibk53YjNObEtnOEtCSEJsY20xQUFVQUFRQU
// tnQVFjS1F4SVNMME52Ym5OMFlXNTBYMjkxZEhCMWRGOHdHZ2t2UTI5dWMzUmhiblFpQ0VOdmJuTjBZVzUwS2hnS0JY
// WmhiSFZsS2d3UUIwb0kvLy8vLy8vLy8vK2dBUVFLWUFvYUwyeHpkRzB2VkhKaGJuTndiM05sWHpGZmIzVjBjSFYwWH
// pBS0VpOURiMjV6ZEdGdWRGOXZkWFJ3ZFhSZk1CSVFMMGRoZEdobGNsOXZkWFJ3ZFhSZk1Cb0hMMGRoZEdobGNpSUdS
// MkYwYUdWeUtnc0tCR0Y0YVhNWUFhQUJBZ3FKQVFvUUwwZGhkR2hsY2w5dmRYUndkWFJmTUFvTmMyRnNhV1JoTG5kbG
// FXZG9kQW9MYzJGc2FXUmhMbUpwWVhNU0ZTOXpZV3hwWkdFdlIyVnRiVjl2ZFhSd2RYUmZNQm9NTDNOaGJHbGtZUzlI
// WlcxdElnUkhaVzF0S2c4S0JXRnNjR2hoRlFBQWdEK2dBUUVxRGdvRVltVjBZUlVBQUlBL29BRUJLZzBLQm5SeVlXNX
// pRaGdCb0FFQ0NpMEtGUzl6WVd4cFpHRXZSMlZ0YlY5dmRYUndkWFJmTUJJQmNCb0lMMU5wWjIxdmFXUWlCMU5wWjIx
// dmFXUVNDbTFoYVc1ZlozSmhjR2dxSFFnRUVBRkNCVzFsWkdsaFNoQVloMHRDeTlTSVBEd0JSMElLU0Q3Q0tod0lCQk
// FCUWdSa1pYTjJTaERrQTBsQnBsWXpQOE9WNzBIcnZ0OUJLamNJQVFnSUVBRkNEWE5oYkdsa1lTNTNaV2xuYUhSS0lM
// cFhENzZ1S2VtKzJkZnpQY0x3Wmo2RVNKSys0TERVdk9Rbll6NVM2bDIrS2hjSUFSQUJRZ3R6WVd4cFpHRXVZbWxoYz
// BvRWVONkp2Q3FiQkFnQkNDQUlCQkFCUWc1dmJtNTRPanBNVTFSTlh6RXhORXFBQks4VThiN0JJb3UvSnE2dlBwY2lv
// TDFRajZZNnI5d092U3gvalQvU05xdytCNERsdklFNkpUOEdSaEsrMzgvV1B1clZITDZFQ3lzN1BVOXJ2MWk2Mjc1bX
// U2VTlVSkQ5UGdnb2pMN3BhcWsvRG40ZVB4eFdoYjVValFRL0M4VnJQMGk4WTc2UFJXQy9zWHV5dXlTbmQ3MjZiZisr
// Wkc1RnZVb2dWcjg2N2dpL285NFd2VGhKbUQ1SEtHaytkS3l0UHN6ZlpqdElpZUErRmpXN1BzQW5UYjVzL1UwK3VqMX
// R2MlF6cmI2QmhBZS9oeUkrUDZYbUw3ejFLbE8vYzhWZ1BzdGdGcjh5K0d1L29zQytQdWpRTDc4dmVvbStEbUVDUDZV
// bnFyN2srZFErUHNqbXZQbkVnTDk2NHRhOUE0emJ2b1BWMDc1cWJzOCt6VTRTUHpvVjk3NEdlV2UveThzQ3Z6WjloRD
// Y2cUJTOU5FNEF2eW9qaWIzQzJuRSs0SlVrdnFFVDRMN28vOG8rcTF5UXZrS0VRYjZTMjRFL0ZzZ1RQemZQdDc4Zmk1
// bStOTWhHUCtDQnd6NVZPeUkvdWdINlByZVVrYnpReXRPKzl4Wkh2OUI5OWI2TE54bStiQUZKUHEwUHpqNVRBTWkrN2
// h0MVBzZEFMVDg5TWl5L20yaml2S1l3aHI1Q3Z0Nit2U2tndlFkRnZiNTJkNUUrejZtY1BwQ1o1VDdXTzNJL3VFQThQ
// aEVQd0wzd2Q2RSs1OXNGUGlBcDViN0x1SFErdFp4SHZuM2hFRDlVeFRtL2tJR2dQUjdBTWIvU3R5QS9XVzB6UDBwRV
// k3OWhTaVk5NnBHbXZsV3NCcjI3YXlXL3Q0QVZQc1p3WFQzZEhFSy9JeXBPUDZDQ3dUN3g4d0UvS3BzSUNBRUlJQWdJ
// RUFGQ0RtOXVibmc2T2t4VFZFMWZNVEUxU29BSWNac2d2N2J6Y1QzbkFYWS85c0RrUHE3a0I3NUtqQ3kvcEVFRHY0ZX
// RFNy9GZ0lFL2h2bHJ2b0EvdWp6VHpiKysyaXBXdjAvYm03NHdJQVErTzgxWlAvOUhrcjF3RWpVL2dwcWF1MXFsRWIv
// c1VPZytBdlk2dm9rQlNMK2tIK0krSHlwMFA1OUR1NzV2cmNrOWZBcjR2cVdubGordkZSdytpQSs1UHQyc1BqKzlWSk
// 8vbzlJTFBzbmgxRDBQUndzK3NBQXp2NU1XUnI5RjVsUytqVlQvdm14N2pENGNRemsvK1hQOVBnOGlhYjNvOWdXL0Ji
// K29QaWh6ZEQ5WEY5MC90YkdBdlVXTTdyNm9ZdDArdVhxSnYxeUpEVDc2RVpBOU9QMUtQYm0wT1QvT1N2TStIbHMxUF
// JaLzc3N3Q5TWMrWjJpOFBxS1NuYit5NmU2K2JuY09QcXJYNkQ1T1Z6dys5ZURVdmQ0aHFMNmZxdGkrNVg0a1ArUU5w
// ajZQaVdnK01wakZQNDExa0w4eUZYMDgvcG5GUE0rL05UdmhIZzYvem8yMVBuYU5KRDk2cVZ3N2dHY01QOTFRT0x4bD
// FHKy9iWG5Hdm5TUkd6KzBEa08rcHR1Z3ZvSzlYRDBsRWZFOW93NEp2MmhqMEwwS3hSSysxQjB5UGlldUR6NVgrS3k5
// djJjaXY1eTZxVDREUW8wOUkwWU92MEUvRkwxRys3USszWkRXdnE3SGJyL01YRHMrNGtkSFB1a1hrajh4SXVZK1Rhcz
// NQemJYRGI5eWJ0US9qamduUFRGNUg3MXRad2EvbVNhT3ZPVDlPcjkyNU1ZOGRucjhQRVRMaXI1L3lDby9HOWI2UGd2
// WEtEL2dmNHMreUFGSnZ6TnkzajNTa1UyL0Z1bWJ2OUxXQUQrdENsTSszREVJUDJLNWVqOWlXSlUrVzZUNHZ2VkMzVD
// d4UHdJL3p6VkZQOS9Lb3o3bldySTh0elUzUDlIL0pENGl5WVUvTlFxZHZ3b3lmajczOUFVL2JKNWpQckYxWDd4bjhO
// RTk4VkFFUDFEL2l6Kzh3cHEvMllDM3ZyTGRNTDh4U2lpK0dYdjNQZEkyM3J4QkJZQStjbHJEUEhRN0JiOGMrcWM4Sz
// UxTFB0ZDRLYjg4OEZVLzRVNlh2cll4MnI3Y2tvKyt0MjhEdnZpZ2liOURVNFMrdWhZNXZ5WUN6YjdSTUNRL1hBb1VQ
// d2NWYno1NEd2UzhMRTJtUDN3MjQ3NjllWWc4cUQ1V3ZTWXJJcjZZTW5tK2wrTm9QbFh0TnI0WTJWbSthbHdwUHhyQU
// hMMHJsNGMrdThvRlA3Nk5mVDkrVCtrK1plYkV2OVFUQ3IvdHJKTStka09sdm9zYzRyNW1yOEsrMnpHN1BmL2E2NzZh
// YWFNK01hMlRQa0FkcWo2RTJZOCsyN0dNdjNOcFBUNzZraCs5YVJPVVBkSlgzejByR1ZZL3lQaTd2T0dqeHo2ZEZ4WS
// 9qN3VwdnA1N0c3OWNqNjI5RWxxWHZ4bkdvTDYrMGhjK0ZWUTB2NUlpWXo3WmZEQStuRnY3UG9DcWh6K0hoSzIvNVpZ
// N08zWDR3ejUyU3JJOWRGNkd2azRWeWI0TDJVNCt2d2NzdnJ6UlBEK3ZoQjAvSWY5eVAva1FxcjhMclpjK0JqWWxQNE
// ZmQnI4K3hxUy9QQU5GdmNDb3dyNlNyZ2EvT2hFTVBjWlRjajZHcjdFODRGUWx2WTBadzc0djd4RytmTGlkdmlBdlVE
// OXdnNm85TzF5bXZnOStGYjg2ZUlPL09nM1R2ZHU2WFQvMElUVStzTVNRUGlxWkFnZ0JDRUFRQVVJT2IyNXVlRG82VE
// ZOVVRWOHhNVFpLZ0FMYUI0Ry9TMzJPdnVzempyNCsvNWEvS3BjVnZ5UUR2TDVNcmU2OVVhMVpQZ0ZQbGI1OGphMisz
// Z3VVdnJsWE5MNFJzcVk5ajdNbVA5a05HNzlkdkRXOWhRa3FQdVFlRHIrSTFnTS9iaWdSdm5ZWUx6NnRTeUEvZTdsVH
// YzNFllajNNeXBtK1NySUxQc2NLZkQ1RUIyTStHUTRFUGwvcW96Mkg1S2k5Q0NHaXZndGhLTC9MK2FlK2N2anR2dVJ6
// bWI4MHp1eStjUHdnUGd0Z0hMK2tUKzArK1lWYXZuUExCVDVCQkxtK2w1NFd2NFAwNVQ3Q3FFaytuNVRkdmxkNlRiNG
// lpdXM5MmVOdHY5M1RPVDdpRWhhK3FMQkJQVVRoaEQvLzQwdS9BU0RtUGxlWUM3LzdteWE4dU4yN1B0N25ZVDNsNTht
// K2J3L3p2YTNWVno2eUliKytXaGdLQVhnU0V3b1JDQUVTRFFvREVnRnVDZ0lJRUFvQ0NBUmlGQW9CY0JJUENnMElBUk
// lKQ2dNU0FXNEtBZ2dCUWdJUUVRPT0iLCJyYXNnb3MiOjQsInNlY3VlbmNpYSI6MTYsInNpbWJvbG8iOiJYQVVVU0Qi
// LCJ0aXBvIjoibHN0bSJ9LCJub3RhIjpudWxsLCJwYXJhbXMiOnsiZXBvY2FzIjp7Im1heCI6bnVsbCwibWluIjpudW
// xsLCJvcHRpbWl6YWJsZSI6ZmFsc2UsInBhc28iOm51bGwsInZhbG9yIjo0fSwiaG9yaXpvbnRlIjp7Im1heCI6bnVs
// bCwibWluIjpudWxsLCJvcHRpbWl6YWJsZSI6ZmFsc2UsInBhc28iOm51bGwsInZhbG9yIjoxMH0sIm9jdWx0YXMiOn
// sibWF4IjpudWxsLCJtaW4iOm51bGwsIm9wdGltaXphYmxlIjpmYWxzZSwicGFzbyI6bnVsbCwidmFsb3IiOjh9LCJy
// ZWVudHJlbm8iOnsibWF4IjpudWxsLCJtaW4iOm51bGwsIm9wdGltaXphYmxlIjpmYWxzZSwicGFzbyI6bnVsbCwidm
// Fsb3IiOjIwMDB9LCJzZWN1ZW5jaWEiOnsibWF4IjpudWxsLCJtaW4iOm51bGwsIm9wdGltaXphYmxlIjpmYWxzZSwi
// cGFzbyI6bnVsbCwidmFsb3IiOjE2fSwic2VtaWxsYSI6eyJtYXgiOm51bGwsIm1pbiI6bnVsbCwib3B0aW1pemFibG
// UiOmZhbHNlLCJwYXNvIjpudWxsLCJ2YWxvciI6M30sInVtYnJhbCI6eyJtYXgiOm51bGwsIm1pbiI6bnVsbCwib3B0
// aW1pemFibGUiOmZhbHNlLCJwYXNvIjpudWxsLCJ2YWxvciI6MC41NH0sInZlbnRhbmEiOnsibWF4IjpudWxsLCJtaW
// 4iOm51bGwsIm9wdGltaXphYmxlIjpmYWxzZSwicGFzbyI6bnVsbCwidmFsb3IiOjMwMDB9fSwicG9zaWNpb24iOm51
// bGwsInRpcG8iOiJpYS5sc3RtIn0seyJlbnRyYWRhcyI6eyJvcmRlbiI6ImNvbXByYS5vcmRlbiJ9LCJpZCI6Im9iam
// V0aXZvX2NvbXByYSIsIm5vdGEiOm51bGwsInBhcmFtcyI6eyJtdWx0aXBsbyI6eyJtYXgiOm51bGwsIm1pbiI6bnVs
// bCwib3B0aW1pemFibGUiOmZhbHNlLCJwYXNvIjpudWxsLCJ2YWxvciI6MS41fX0sInBvc2ljaW9uIjpudWxsLCJ0aX
// BvIjoic2FsaWRhLm9iamV0aXZvX3IifSx7ImVudHJhZGFzIjp7Im9yZGVuIjoidmVudGEub3JkZW4ifSwiaWQiOiJv
// YmpldGl2b192ZW50YSIsIm5vdGEiOm51bGwsInBhcmFtcyI6eyJtdWx0aXBsbyI6eyJtYXgiOm51bGwsIm1pbiI6bn
// VsbCwib3B0aW1pemFibGUiOmZhbHNlLCJwYXNvIjpudWxsLCJ2YWxvciI6MS41fX0sInBvc2ljaW9uIjpudWxsLCJ0
// aXBvIjoic2FsaWRhLm9iamV0aXZvX3IifSx7ImVudHJhZGFzIjp7fSwiaWQiOiJwYXRyIiwibm90YSI6bnVsbCwicG
// FyYW1zIjp7InBlcmlvZG9fYXRyIjp7Im1heCI6bnVsbCwibWluIjpudWxsLCJvcHRpbWl6YWJsZSI6ZmFsc2UsInBh
// c28iOm51bGwsInZhbG9yIjoxNH0sInByZWNpbyI6eyJ2YWxvciI6ImJpZCJ9LCJ2ZW50YW5hIjp7Im1heCI6bnVsbC
// wibWluIjpudWxsLCJvcHRpbWl6YWJsZSI6ZmFsc2UsInBhc28iOm51bGwsInZhbG9yIjoxMDB9fSwicG9zaWNpb24i
// Om51bGwsInRpcG8iOiJpbmRpY2Fkb3IucGVyY2VudGlsX2F0ciJ9LHsiZW50cmFkYXMiOnsib3JkZW4iOiJjb21wcm
// Eub3JkZW4ifSwiaWQiOiJyaWVzZ29fY29tcHJhIiwibm90YSI6bnVsbCwicGFyYW1zIjp7ImxvdGVzIjp7Im1heCI6
// bnVsbCwibWluIjpudWxsLCJvcHRpbWl6YWJsZSI6ZmFsc2UsInBhc28iOm51bGwsInZhbG9yIjowLjAxfX0sInBvc2
// ljaW9uIjpudWxsLCJ0aXBvIjoicmllc2dvLmxvdGVfZmlqbyJ9LHsiZW50cmFkYXMiOnsib3JkZW4iOiJ2ZW50YS5v
// cmRlbiJ9LCJpZCI6InJpZXNnb192ZW50YSIsIm5vdGEiOm51bGwsInBhcmFtcyI6eyJsb3RlcyI6eyJtYXgiOm51bG
// wsIm1pbiI6bnVsbCwib3B0aW1pemFibGUiOmZhbHNlLCJwYXNvIjpudWxsLCJ2YWxvciI6MC4wMX19LCJwb3NpY2lv
// biI6bnVsbCwidGlwbyI6InJpZXNnby5sb3RlX2Zpam8ifSx7ImVudHJhZGFzIjp7InNlcmllIjoicHJlY2lvLmNsb3
// NlIn0sImlkIjoicm9jIiwibm90YSI6bnVsbCwicGFyYW1zIjp7InBlcmlvZG8iOnsibWF4IjpudWxsLCJtaW4iOm51
// bGwsIm9wdGltaXphYmxlIjpmYWxzZSwicGFzbyI6bnVsbCwidmFsb3IiOjEwfX0sInBvc2ljaW9uIjpudWxsLCJ0aX
// BvIjoiaW5kaWNhZG9yLnJvYyJ9LHsiZW50cmFkYXMiOnsic2VyaWUiOiJwcmVjaW8uY2xvc2UifSwiaWQiOiJyc2ki
// LCJub3RhIjpudWxsLCJwYXJhbXMiOnsicGVyaW9kbyI6eyJtYXgiOm51bGwsIm1pbiI6bnVsbCwib3B0aW1pemFibG
// UiOmZhbHNlLCJwYXNvIjpudWxsLCJ2YWxvciI6MTR9fSwicG9zaWNpb24iOm51bGwsInRpcG8iOiJpbmRpY2Fkb3Iu
// cnNpIn0seyJlbnRyYWRhcyI6eyJvcmRlbiI6ImNvbXByYS5vcmRlbiJ9LCJpZCI6InN0b3BfY29tcHJhIiwibm90YS
// I6bnVsbCwicGFyYW1zIjp7Im11bHRpcGxvIjp7Im1heCI6bnVsbCwibWluIjpudWxsLCJvcHRpbWl6YWJsZSI6ZmFs
// c2UsInBhc28iOm51bGwsInZhbG9yIjoyfSwicGVyaW9kb19hdHIiOnsibWF4IjpudWxsLCJtaW4iOm51bGwsIm9wdG
// ltaXphYmxlIjpmYWxzZSwicGFzbyI6bnVsbCwidmFsb3IiOjE0fX0sInBvc2ljaW9uIjpudWxsLCJ0aXBvIjoic2Fs
// aWRhLnN0b3BfYXRyIn0seyJlbnRyYWRhcyI6eyJvcmRlbiI6InZlbnRhLm9yZGVuIn0sImlkIjoic3RvcF92ZW50YS
// IsIm5vdGEiOm51bGwsInBhcmFtcyI6eyJtdWx0aXBsbyI6eyJtYXgiOm51bGwsIm1pbiI6bnVsbCwib3B0aW1pemFi
// bGUiOmZhbHNlLCJwYXNvIjpudWxsLCJ2YWxvciI6Mn0sInBlcmlvZG9fYXRyIjp7Im1heCI6bnVsbCwibWluIjpudW
// xsLCJvcHRpbWl6YWJsZSI6ZmFsc2UsInBhc28iOm51bGwsInZhbG9yIjoxNH19LCJwb3NpY2lvbiI6bnVsbCwidGlw
// byI6InNhbGlkYS5zdG9wX2F0ciJ9LHsiZW50cmFkYXMiOnsic2VuYWwiOiJlbnRyYV92ZW50YS5ldmVudG8ifSwiaW
// QiOiJ2ZW50YSIsIm5vdGEiOm51bGwsInBhcmFtcyI6eyJkaXJlY2Npb24iOnsidmFsb3IiOiJjb3J0byJ9fSwicG9z
// aWNpb24iOm51bGwsInRpcG8iOiJvcmRlbi5tZXJjYWRvIn0seyJlbnRyYWRhcyI6eyJhIjoibHN0bS5wcm9iYWJpbG
// lkYWQiLCJiIjoiYmFqYV9saW1pdGUudmFsb3IifSwiaWQiOiJ2ZW50YV9pYSIsIm5vdGEiOm51bGwsInBhcmFtcyI6
// eyJvcGVyYWRvciI6eyJ2YWxvciI6IjwifX0sInBvc2ljaW9uIjpudWxsLCJ0aXBvIjoibG9naWNhLmNvbXBhcmFyIn
// 0seyJlbnRyYWRhcyI6e30sImlkIjoid3ByIiwibm90YSI6bnVsbCwicGFyYW1zIjp7InBlcmlvZG8iOnsibWF4Ijpu
// dWxsLCJtaW4iOm51bGwsIm9wdGltaXphYmxlIjpmYWxzZSwicGFzbyI6bnVsbCwidmFsb3IiOjE0fSwicHJlY2lvIj
// p7InZhbG9yIjoiYmlkIn19LCJwb3NpY2lvbiI6bnVsbCwidGlwbyI6ImluZGljYWRvci53aWxsaWFtc19yIn1dLCJu
// b21icmUiOiJSZWZlcmVuY2lhIDQwOiBMU1RNIGNvbmdlbGFkbyBlbiBPTk5YIHNvYnJlIFJTSSwgUk9DLCBwZXJjZW
// 50aWwgZGUgQVRSIHkgV2lsbGlhbXMgJVIiLCJwcm9waWV0YXJpbyI6bnVsbCwic2NoZW1hX3ZlcnNpb24iOiIxLjEi
// LCJzaW1ib2xvX3Bvcl9kZWZlY3RvIjoiWEFVVVNEIiwidGltZWZyYW1lIjoiSDEifQ==
// forja-grafo-fin
#property copyright "Generado por Forja"
#property version   "1.00"

#include <Trade/Trade.mqh>

//--- parametros de la estrategia
input double baja_limite_valor = 0.46; // baja_limite.valor: fijo
input string compra_direccion = "largo"; // compra.direccion: largo|corto
input int lstm_epocas = 4; // lstm.epocas: fijo
input int lstm_horizonte = 10; // lstm.horizonte: fijo
input int lstm_ocultas = 8; // lstm.ocultas: fijo
input int lstm_reentreno = 2000; // lstm.reentreno: fijo
input int lstm_secuencia = 16; // lstm.secuencia: fijo
input int lstm_semilla = 3; // lstm.semilla: fijo
input double lstm_umbral = 0.54; // lstm.umbral: fijo
input int lstm_ventana = 3000; // lstm.ventana: fijo
input double objetivo_compra_multiplo = 1.5; // objetivo_compra.multiplo: fijo
input double objetivo_venta_multiplo = 1.5; // objetivo_venta.multiplo: fijo
input int patr_periodo_atr = 14; // patr.periodo_atr: fijo
input string patr_precio = "bid"; // patr.precio: bid|medio
input int patr_ventana = 100; // patr.ventana: fijo
input double riesgo_compra_lotes = 0.01; // riesgo_compra.lotes: fijo
input double riesgo_venta_lotes = 0.01; // riesgo_venta.lotes: fijo
input int roc_periodo = 10; // roc.periodo: fijo
input int rsi_periodo = 14; // rsi.periodo: fijo
input double stop_compra_multiplo = 2.0; // stop_compra.multiplo: fijo
input int stop_compra_periodo_atr = 14; // stop_compra.periodo_atr: fijo
input double stop_venta_multiplo = 2.0; // stop_venta.multiplo: fijo
input int stop_venta_periodo_atr = 14; // stop_venta.periodo_atr: fijo
input string venta_direccion = "corto"; // venta.direccion: largo|corto
input string venta_ia_operador = "<"; // venta_ia.operador: >|<|>=|<=|==|!=
input int wpr_periodo = 14; // wpr.periodo: fijo
input string wpr_precio = "bid"; // wpr.precio: bid|medio
//--- operativa
input long   ForjaMagico = 49065855;  // numero magico base (cada orden suma su indice)
input double ForjaSpreadMaximo = 0.0;  // en puntos; 0 = sin filtro
input int    ForjaDeslizamiento = 10;  // desviacion admitida, en puntos
input bool   ForjaVolcado = false;  // al acabar, escribe sus operaciones (para la paridad)
input bool   ForjaVigilancia = false;  // en la cuenta demo, reescribe su volcado en cada barra (watchdog)
input bool   ForjaDiagnostico = false;  // en cada barra, escribe el valor de cada nodo

const ENUM_TIMEFRAMES FORJA_TF = PERIOD_H1;
int FORJA_PROFUNDIDAD = 26;  // barras cerradas en cada array

CTrade   comercio;
datetime ultima_barra = 0;
bool     arrancado = false;
int      forja_barra = 0;  // barras de la estrategia desde que arranco el EA
int      diagnostico = INVALID_HANDLE;
datetime t_barra[];
double   s_vacio[1];  // el nivel de la direccion que una orden no usa

//--- arrays: el indice 0 es la ultima barra cerrada
double s_baja_limite_valor[];
double s_entra_compra_evento[];
double s_entra_venta_evento[];
double s_lstm_probabilidad[];
double s_lstm_senal[];
double s_patr_valor[];
double s_precio_close[];
double s_roc_valor[];
double s_rsi_valor[];
double s_stop_compra_atr[];
double s_stop_venta_atr[];
double s_venta_ia_senal[];
double s_wpr_valor[];

int h_patr = INVALID_HANDLE;
double atr_patr[];

int h_rsi = INVALID_HANDLE;
int h_wpr = INVALID_HANDLE;
long  onnx_lstm = INVALID_HANDLE;
uchar modelo_lstm[] = { 8, 8, 18, 7, 112, 121, 116, 111, 114, 99, 104, 26, 6, 50, 46, 49, 53, 46, 48, 58, 149, 31, 10, 36, 10, 1, 120, 10, 5, 109, 101, 100, 105, 97, 18, 13, 47, 83, 117, 98, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 4, 47, 83, 117, 98, 34, 3, 83, 117, 98, 10, 47, 10, 13, 47, 83, 117, 98, 95, 111, 117, 116, 112, 117, 116, 95, 48, 10, 4, 100, 101, 115, 118, 18, 13, 47, 68, 105, 118, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 4, 47, 68, 105, 118, 34, 3, 68, 105, 118, 10, 57, 10, 13, 47, 68, 105, 118, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 20, 47, 108, 115, 116, 109, 47, 83, 104, 97, 112, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 11, 47, 108, 115, 116, 109, 47, 83, 104, 97, 112, 101, 34, 5, 83, 104, 97, 112, 101, 10, 77, 18, 23, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 14, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 34, 8, 67, 111, 110, 115, 116, 97, 110, 116, 42, 24, 10, 5, 118, 97, 108, 117, 101, 42, 12, 16, 7, 74, 8, 0, 0, 0, 0, 0, 0, 0, 0, 160, 1, 4, 10, 105, 10, 20, 47, 108, 115, 116, 109, 47, 83, 104, 97, 112, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 10, 23, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 21, 47, 108, 115, 116, 109, 47, 71, 97, 116, 104, 101, 114, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 12, 47, 108, 115, 116, 109, 47, 71, 97, 116, 104, 101, 114, 34, 6, 71, 97, 116, 104, 101, 114, 42, 11, 10, 4, 97, 120, 105, 115, 24, 0, 160, 1, 2, 10, 83, 18, 25, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 49, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 16, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 49, 34, 8, 67, 111, 110, 115, 116, 97, 110, 116, 42, 26, 10, 5, 118, 97, 108, 117, 101, 42, 14, 8, 1, 16, 7, 74, 8, 1, 0, 0, 0, 0, 0, 0, 0, 160, 1, 4, 10, 71, 18, 18, 111, 110, 110, 120, 58, 58, 85, 110, 115, 113, 117, 101, 101, 122, 101, 95, 49, 56, 26, 11, 67, 111, 110, 115, 116, 97, 110, 116, 95, 49, 50, 34, 8, 67, 111, 110, 115, 116, 97, 110, 116, 42, 26, 10, 5, 118, 97, 108, 117, 101, 42, 14, 8, 1, 16, 7, 74, 8, 0, 0, 0, 0, 0, 0, 0, 0, 160, 1, 4, 10, 97, 10, 21, 47, 108, 115, 116, 109, 47, 71, 97, 116, 104, 101, 114, 95, 111, 117, 116, 112, 117, 116, 95, 48, 10, 18, 111, 110, 110, 120, 58, 58, 85, 110, 115, 113, 117, 101, 101, 122, 101, 95, 49, 56, 18, 24, 47, 108, 115, 116, 109, 47, 85, 110, 115, 113, 117, 101, 101, 122, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 15, 47, 108, 115, 116, 109, 47, 85, 110, 115, 113, 117, 101, 101, 122, 101, 34, 9, 85, 110, 115, 113, 117, 101, 101, 122, 101, 10, 83, 18, 25, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 50, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 16, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 50, 34, 8, 67, 111, 110, 115, 116, 97, 110, 116, 42, 26, 10, 5, 118, 97, 108, 117, 101, 42, 14, 8, 1, 16, 7, 74, 8, 8, 0, 0, 0, 0, 0, 0, 0, 160, 1, 4, 10, 138, 1, 10, 25, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 49, 95, 111, 117, 116, 112, 117, 116, 95, 48, 10, 24, 47, 108, 115, 116, 109, 47, 85, 110, 115, 113, 117, 101, 101, 122, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 10, 25, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 50, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 21, 47, 108, 115, 116, 109, 47, 67, 111, 110, 99, 97, 116, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 12, 47, 108, 115, 116, 109, 47, 67, 111, 110, 99, 97, 116, 34, 6, 67, 111, 110, 99, 97, 116, 42, 11, 10, 4, 97, 120, 105, 115, 24, 0, 160, 1, 2, 10, 119, 10, 21, 47, 108, 115, 116, 109, 47, 67, 111, 110, 99, 97, 116, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 30, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 79, 102, 83, 104, 97, 112, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 21, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 79, 102, 83, 104, 97, 112, 101, 34, 15, 67, 111, 110, 115, 116, 97, 110, 116, 79, 102, 83, 104, 97, 112, 101, 42, 22, 10, 5, 118, 97, 108, 117, 101, 42, 10, 8, 1, 16, 1, 74, 4, 0, 0, 0, 0, 160, 1, 4, 10, 86, 10, 13, 47, 68, 105, 118, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 24, 47, 108, 115, 116, 109, 47, 84, 114, 97, 110, 115, 112, 111, 115, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 15, 47, 108, 115, 116, 109, 47, 84, 114, 97, 110, 115, 112, 111, 115, 101, 34, 9, 84, 114, 97, 110, 115, 112, 111, 115, 101, 42, 15, 10, 4, 112, 101, 114, 109, 64, 1, 64, 0, 64, 2, 160, 1, 7, 10, 241, 1, 10, 24, 47, 108, 115, 116, 109, 47, 84, 114, 97, 110, 115, 112, 111, 115, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 10, 14, 111, 110, 110, 120, 58, 58, 76, 83, 84, 77, 95, 49, 49, 52, 10, 14, 111, 110, 110, 120, 58, 58, 76, 83, 84, 77, 95, 49, 49, 53, 10, 14, 111, 110, 110, 120, 58, 58, 76, 83, 84, 77, 95, 49, 49, 54, 10, 0, 10, 30, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 79, 102, 83, 104, 97, 112, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 10, 30, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 79, 102, 83, 104, 97, 112, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 19, 47, 108, 115, 116, 109, 47, 76, 83, 84, 77, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 19, 47, 108, 115, 116, 109, 47, 76, 83, 84, 77, 95, 111, 117, 116, 112, 117, 116, 95, 49, 18, 19, 47, 108, 115, 116, 109, 47, 76, 83, 84, 77, 95, 111, 117, 116, 112, 117, 116, 95, 50, 26, 10, 47, 108, 115, 116, 109, 47, 76, 83, 84, 77, 34, 4, 76, 83, 84, 77, 42, 18, 10, 11, 104, 105, 100, 100, 101, 110, 95, 115, 105, 122, 101, 24, 8, 160, 1, 2, 10, 83, 18, 25, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 51, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 16, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 51, 34, 8, 67, 111, 110, 115, 116, 97, 110, 116, 42, 26, 10, 5, 118, 97, 108, 117, 101, 42, 14, 8, 1, 16, 7, 74, 8, 1, 0, 0, 0, 0, 0, 0, 0, 160, 1, 4, 10, 96, 10, 19, 47, 108, 115, 116, 109, 47, 76, 83, 84, 77, 95, 111, 117, 116, 112, 117, 116, 95, 48, 10, 25, 47, 108, 115, 116, 109, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 51, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 22, 47, 108, 115, 116, 109, 47, 83, 113, 117, 101, 101, 122, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 13, 47, 108, 115, 116, 109, 47, 83, 113, 117, 101, 101, 122, 101, 34, 7, 83, 113, 117, 101, 101, 122, 101, 10, 99, 10, 22, 47, 108, 115, 116, 109, 47, 83, 113, 117, 101, 101, 122, 101, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 26, 47, 108, 115, 116, 109, 47, 84, 114, 97, 110, 115, 112, 111, 115, 101, 95, 49, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 17, 47, 108, 115, 116, 109, 47, 84, 114, 97, 110, 115, 112, 111, 115, 101, 95, 49, 34, 9, 84, 114, 97, 110, 115, 112, 111, 115, 101, 42, 15, 10, 4, 112, 101, 114, 109, 64, 1, 64, 0, 64, 2, 160, 1, 7, 10, 67, 18, 18, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 9, 47, 67, 111, 110, 115, 116, 97, 110, 116, 34, 8, 67, 111, 110, 115, 116, 97, 110, 116, 42, 24, 10, 5, 118, 97, 108, 117, 101, 42, 12, 16, 7, 74, 8, 255, 255, 255, 255, 255, 255, 255, 255, 160, 1, 4, 10, 96, 10, 26, 47, 108, 115, 116, 109, 47, 84, 114, 97, 110, 115, 112, 111, 115, 101, 95, 49, 95, 111, 117, 116, 112, 117, 116, 95, 48, 10, 18, 47, 67, 111, 110, 115, 116, 97, 110, 116, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 16, 47, 71, 97, 116, 104, 101, 114, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 7, 47, 71, 97, 116, 104, 101, 114, 34, 6, 71, 97, 116, 104, 101, 114, 42, 11, 10, 4, 97, 120, 105, 115, 24, 1, 160, 1, 2, 10, 137, 1, 10, 16, 47, 71, 97, 116, 104, 101, 114, 95, 111, 117, 116, 112, 117, 116, 95, 48, 10, 13, 115, 97, 108, 105, 100, 97, 46, 119, 101, 105, 103, 104, 116, 10, 11, 115, 97, 108, 105, 100, 97, 46, 98, 105, 97, 115, 18, 21, 47, 115, 97, 108, 105, 100, 97, 47, 71, 101, 109, 109, 95, 111, 117, 116, 112, 117, 116, 95, 48, 26, 12, 47, 115, 97, 108, 105, 100, 97, 47, 71, 101, 109, 109, 34, 4, 71, 101, 109, 109, 42, 15, 10, 5, 97, 108, 112, 104, 97, 21, 0, 0, 128, 63, 160, 1, 1, 42, 14, 10, 4, 98, 101, 116, 97, 21, 0, 0, 128, 63, 160, 1, 1, 42, 13, 10, 6, 116, 114, 97, 110, 115, 66, 24, 1, 160, 1, 2, 10, 45, 10, 21, 47, 115, 97, 108, 105, 100, 97, 47, 71, 101, 109, 109, 95, 111, 117, 116, 112, 117, 116, 95, 48, 18, 1, 112, 26, 8, 47, 83, 105, 103, 109, 111, 105, 100, 34, 7, 83, 105, 103, 109, 111, 105, 100, 18, 10, 109, 97, 105, 110, 95, 103, 114, 97, 112, 104, 42, 29, 8, 4, 16, 1, 66, 5, 109, 101, 100, 105, 97, 74, 16, 24, 135, 75, 66, 203, 212, 136, 60, 60, 1, 71, 66, 10, 72, 62, 194, 42, 28, 8, 4, 16, 1, 66, 4, 100, 101, 115, 118, 74, 16, 228, 3, 73, 65, 166, 86, 51, 63, 195, 149, 239, 65, 235, 190, 223, 65, 42, 55, 8, 1, 8, 8, 16, 1, 66, 13, 115, 97, 108, 105, 100, 97, 46, 119, 101, 105, 103, 104, 116, 74, 32, 186, 87, 15, 190, 174, 41, 233, 190, 217, 215, 243, 61, 194, 240, 102, 62, 132, 72, 146, 190, 224, 176, 212, 188, 228, 39, 99, 62, 82, 234, 93, 190, 42, 23, 8, 1, 16, 1, 66, 11, 115, 97, 108, 105, 100, 97, 46, 98, 105, 97, 115, 74, 4, 120, 222, 137, 188, 42, 155, 4, 8, 1, 8, 32, 8, 4, 16, 1, 66, 14, 111, 110, 110, 120, 58, 58, 76, 83, 84, 77, 95, 49, 49, 52, 74, 128, 4, 175, 20, 241, 190, 193, 34, 139, 191, 38, 174, 175, 62, 151, 34, 160, 189, 80, 143, 166, 58, 175, 220, 14, 189, 44, 127, 141, 63, 210, 54, 172, 62, 7, 128, 229, 188, 129, 58, 37, 63, 6, 70, 18, 190, 223, 207, 214, 62, 234, 213, 28, 190, 132, 11, 43, 59, 61, 79, 107, 191, 88, 186, 219, 190, 102, 187, 165, 61, 80, 144, 253, 62, 8, 40, 140, 190, 233, 106, 169, 63, 14, 126, 30, 63, 28, 86, 133, 190, 84, 141, 4, 63, 11, 197, 107, 63, 72, 188, 99, 190, 143, 69, 96, 191, 177, 123, 178, 187, 36, 167, 119, 189, 186, 109, 255, 190, 100, 110, 69, 189, 74, 32, 86, 191, 58, 238, 8, 191, 163, 222, 22, 189, 56, 73, 152, 62, 71, 40, 105, 62, 116, 172, 173, 62, 204, 223, 102, 59, 72, 137, 224, 62, 22, 53, 187, 62, 192, 39, 77, 190, 108, 253, 77, 62, 186, 61, 109, 191, 100, 51, 173, 190, 129, 132, 7, 191, 135, 34, 62, 63, 165, 230, 47, 188, 245, 42, 83, 191, 115, 197, 96, 62, 203, 96, 22, 191, 50, 248, 107, 191, 162, 192, 190, 62, 232, 208, 47, 191, 47, 122, 137, 190, 14, 97, 2, 63, 165, 39, 170, 190, 228, 249, 212, 62, 62, 200, 230, 188, 249, 196, 128, 191, 122, 226, 214, 189, 3, 140, 219, 190, 131, 213, 211, 190, 106, 110, 207, 62, 205, 78, 18, 63, 58, 21, 247, 190, 6, 121, 103, 191, 203, 203, 2, 191, 54, 125, 132, 62, 186, 168, 20, 189, 52, 78, 0, 191, 42, 35, 137, 189, 194, 218, 113, 62, 224, 149, 36, 190, 161, 19, 224, 190, 232, 255, 202, 62, 171, 92, 144, 190, 66, 132, 65, 190, 146, 219, 129, 63, 22, 200, 19, 63, 55, 207, 183, 191, 31, 139, 153, 190, 52, 200, 70, 63, 224, 129, 195, 62, 85, 59, 34, 63, 186, 1, 250, 62, 183, 148, 145, 188, 208, 202, 211, 190, 247, 22, 71, 191, 208, 125, 245, 190, 139, 55, 25, 190, 108, 1, 73, 62, 173, 15, 206, 62, 83, 0, 200, 190, 238, 27, 117, 62, 199, 64, 45, 63, 61, 50, 44, 191, 155, 104, 226, 188, 166, 48, 134, 190, 66, 190, 222, 190, 189, 41, 32, 189, 7, 69, 189, 190, 118, 119, 145, 62, 207, 169, 156, 62, 144, 153, 229, 62, 214, 59, 114, 63, 184, 64, 60, 62, 17, 15, 192, 189, 240, 119, 161, 62, 231, 219, 5, 62, 32, 41, 229, 190, 203, 184, 116, 62, 181, 156, 71, 190, 125, 225, 16, 63, 84, 197, 57, 191, 144, 129, 160, 61, 30, 192, 49, 191, 210, 183, 32, 63, 89, 109, 51, 63, 74, 68, 99, 191, 97, 74, 38, 61, 234, 145, 166, 190, 85, 172, 6, 189, 187, 107, 37, 191, 183, 128, 21, 62, 198, 112, 93, 61, 221, 28, 66, 191, 35, 42, 78, 63, 160, 130, 193, 62, 241, 243, 1, 63, 42, 155, 8, 8, 1, 8, 32, 8, 8, 16, 1, 66, 14, 111, 110, 110, 120, 58, 58, 76, 83, 84, 77, 95, 49, 49, 53, 74, 128, 8, 113, 155, 32, 191, 182, 243, 113, 61, 231, 1, 118, 63, 246, 192, 228, 62, 174, 228, 7, 190, 74, 140, 44, 191, 164, 65, 3, 191, 135, 173, 19, 191, 197, 128, 129, 63, 134, 249, 107, 190, 128, 63, 186, 60, 211, 205, 191, 190, 218, 42, 86, 191, 79, 219, 155, 190, 48, 32, 4, 62, 59, 205, 89, 63, 255, 71, 146, 189, 112, 18, 53, 63, 130, 154, 154, 187, 90, 165, 17, 191, 236, 80, 232, 62, 2, 246, 58, 190, 137, 1, 72, 191, 164, 31, 226, 62, 31, 42, 116, 63, 159, 67, 187, 190, 111, 173, 201, 61, 124, 10, 248, 190, 165, 167, 150, 63, 175, 21, 28, 62, 136, 15, 185, 62, 221, 172, 62, 63, 189, 84, 147, 191, 163, 210, 11, 62, 201, 225, 212, 61, 15, 71, 11, 62, 176, 0, 51, 191, 147, 22, 70, 191, 69, 230, 84, 190, 141, 84, 255, 190, 108, 123, 140, 62, 28, 67, 57, 63, 249, 115, 253, 62, 15, 34, 105, 189, 232, 246, 5, 191, 5, 191, 168, 62, 40, 115, 116, 63, 87, 23, 221, 63, 181, 177, 128, 189, 69, 140, 238, 190, 168, 98, 221, 62, 185, 122, 137, 191, 92, 137, 13, 62, 250, 17, 144, 61, 56, 253, 74, 61, 185, 180, 57, 63, 206, 74, 243, 62, 30, 91, 53, 61, 22, 127, 239, 190, 237, 244, 199, 62, 103, 104, 188, 62, 162, 146, 157, 191, 178, 233, 238, 190, 110, 119, 14, 62, 170, 215, 232, 62, 78, 87, 60, 62, 245, 224, 212, 189, 222, 33, 168, 190, 159, 170, 216, 190, 229, 126, 36, 63, 228, 13, 166, 62, 143, 137, 104, 62, 50, 152, 197, 63, 141, 117, 144, 191, 50, 21, 125, 60, 254, 153, 197, 60, 207, 191, 53, 59, 225, 30, 14, 191, 206, 141, 181, 62, 118, 141, 36, 63, 122, 169, 92, 59, 128, 103, 12, 63, 221, 80, 56, 188, 101, 212, 111, 191, 109, 121, 198, 190, 116, 145, 27, 63, 180, 14, 67, 190, 166, 219, 160, 190, 130, 189, 92, 61, 37, 17, 241, 61, 163, 14, 9, 191, 104, 99, 208, 189, 10, 197, 18, 190, 212, 29, 50, 62, 39, 174, 15, 62, 87, 248, 172, 189, 191, 103, 34, 191, 156, 186, 169, 62, 3, 66, 141, 61, 35, 70, 14, 191, 65, 63, 20, 189, 70, 251, 180, 62, 221, 144, 214, 190, 174, 199, 110, 191, 204, 92, 59, 62, 226, 71, 71, 62, 233, 23, 146, 63, 49, 34, 230, 62, 77, 171, 55, 63, 54, 215, 13, 191, 114, 110, 212, 63, 142, 56, 39, 61, 49, 121, 31, 189, 109, 103, 6, 191, 153, 38, 142, 188, 228, 253, 58, 191, 118, 228, 198, 60, 118, 122, 252, 60, 68, 203, 138, 190, 127, 200, 42, 63, 27, 214, 250, 62, 11, 215, 40, 63, 224, 127, 139, 62, 200, 1, 73, 191, 51, 114, 222, 61, 210, 145, 77, 191, 22, 233, 155, 191, 210, 214, 0, 63, 173, 10, 83, 62, 220, 49, 8, 63, 98, 185, 122, 63, 98, 88, 149, 62, 91, 164, 248, 190, 245, 66, 221, 62, 241, 63, 2, 63, 207, 53, 69, 63, 223, 202, 163, 62, 231, 90, 178, 60, 183, 53, 55, 63, 209, 255, 36, 62, 34, 201, 133, 63, 53, 10, 157, 191, 10, 50, 126, 62, 247, 244, 5, 63, 108, 158, 99, 62, 177, 117, 95, 188, 103, 240, 209, 61, 241, 80, 4, 63, 80, 255, 139, 63, 188, 194, 154, 191, 217, 128, 183, 190, 178, 221, 48, 191, 49, 74, 40, 190, 25, 123, 247, 61, 210, 54, 222, 188, 65, 5, 128, 62, 114, 90, 195, 60, 116, 59, 5, 191, 28, 250, 167, 60, 43, 157, 75, 62, 215, 120, 41, 191, 60, 240, 85, 63, 225, 78, 151, 190, 182, 49, 218, 190, 220, 146, 143, 190, 183, 111, 3, 190, 248, 160, 137, 191, 67, 83, 132, 190, 186, 22, 57, 191, 38, 2, 205, 190, 209, 48, 36, 63, 92, 10, 20, 63, 7, 21, 111, 62, 120, 26, 244, 188, 44, 77, 166, 63, 124, 54, 227, 190, 189, 121, 136, 60, 168, 62, 86, 189, 38, 43, 34, 190, 152, 50, 121, 190, 151, 227, 104, 62, 85, 237, 54, 190, 24, 217, 89, 190, 106, 92, 41, 63, 26, 192, 28, 189, 43, 151, 135, 62, 187, 202, 5, 63, 190, 141, 125, 63, 126, 79, 233, 62, 101, 230, 196, 191, 212, 19, 10, 191, 237, 172, 147, 62, 118, 67, 165, 190, 139, 28, 226, 190, 102, 175, 194, 190, 219, 49, 187, 61, 255, 218, 235, 190, 154, 105, 163, 62, 49, 173, 147, 62, 64, 29, 170, 62, 132, 217, 143, 62, 219, 177, 140, 191, 115, 105, 61, 62, 250, 146, 31, 189, 105, 19, 148, 61, 210, 87, 223, 61, 43, 25, 86, 63, 200, 248, 187, 188, 225, 163, 199, 62, 157, 23, 22, 63, 143, 187, 169, 190, 158, 123, 27, 191, 92, 143, 173, 189, 18, 90, 151, 191, 25, 198, 160, 190, 190, 210, 23, 62, 21, 84, 52, 191, 146, 34, 99, 62, 217, 124, 48, 62, 156, 91, 251, 62, 128, 170, 135, 63, 135, 132, 173, 191, 229, 150, 59, 59, 117, 248, 195, 62, 118, 74, 178, 61, 116, 94, 134, 190, 78, 21, 201, 190, 11, 217, 78, 62, 191, 7, 44, 190, 188, 209, 60, 63, 175, 132, 29, 63, 33, 255, 114, 63, 249, 16, 170, 191, 11, 173, 151, 62, 6, 54, 37, 63, 129, 95, 6, 191, 62, 198, 164, 191, 60, 3, 69, 189, 192, 168, 194, 190, 146, 174, 6, 191, 58, 17, 12, 61, 198, 83, 114, 62, 134, 175, 177, 60, 224, 84, 37, 189, 141, 25, 195, 190, 47, 239, 17, 190, 124, 184, 157, 190, 32, 47, 80, 63, 112, 131, 170, 61, 59, 92, 166, 190, 15, 126, 21, 191, 58, 120, 131, 191, 58, 13, 211, 189, 219, 186, 93, 63, 244, 33, 53, 62, 176, 196, 144, 62, 42, 153, 2, 8, 1, 8, 64, 16, 1, 66, 14, 111, 110, 110, 120, 58, 58, 76, 83, 84, 77, 95, 49, 49, 54, 74, 128, 2, 218, 7, 129, 191, 75, 125, 142, 190, 235, 51, 142, 190, 62, 255, 150, 191, 42, 151, 21, 191, 36, 3, 188, 190, 76, 173, 238, 189, 81, 173, 89, 62, 1, 79, 149, 190, 124, 141, 173, 190, 222, 11, 148, 190, 185, 87, 52, 190, 17, 178, 166, 61, 143, 179, 38, 63, 217, 13, 27, 191, 93, 188, 53, 189, 133, 9, 42, 62, 228, 30, 14, 191, 136, 214, 3, 63, 110, 40, 17, 190, 118, 24, 47, 62, 173, 75, 32, 63, 123, 185, 83, 191, 126, 24, 122, 61, 204, 202, 153, 190, 74, 178, 11, 62, 199, 10, 124, 62, 68, 7, 99, 62, 25, 14, 4, 62, 95, 234, 163, 61, 135, 228, 168, 189, 8, 33, 162, 190, 11, 97, 40, 191, 203, 249, 167, 190, 114, 248, 237, 190, 228, 115, 153, 191, 52, 206, 236, 190, 112, 252, 32, 62, 11, 96, 28, 191, 164, 79, 237, 62, 249, 133, 90, 190, 115, 203, 5, 62, 65, 4, 185, 190, 151, 158, 22, 191, 131, 244, 229, 62, 194, 168, 73, 62, 159, 148, 221, 190, 87, 122, 77, 190, 34, 138, 235, 61, 217, 227, 109, 191, 221, 211, 57, 62, 226, 18, 22, 190, 168, 176, 65, 61, 68, 225, 132, 63, 255, 227, 75, 191, 1, 32, 230, 62, 87, 152, 11, 191, 251, 155, 38, 188, 184, 221, 187, 62, 222, 231, 97, 61, 229, 231, 201, 190, 111, 15, 243, 189, 173, 213, 87, 62, 178, 33, 191, 190, 90, 24, 10, 1, 120, 18, 19, 10, 17, 8, 1, 18, 13, 10, 3, 18, 1, 110, 10, 2, 8, 16, 10, 2, 8, 4, 98, 20, 10, 1, 112, 18, 15, 10, 13, 8, 1, 18, 9, 10, 3, 18, 1, 110, 10, 2, 8, 1, 66, 2, 16, 17 };



int h_stop_compra = INVALID_HANDLE;
int h_stop_venta = INVALID_HANDLE;

//+------------------------------------------------------------------+
//| Lo que el EA recuerda de cada orden pendiente y de cada posicion.|
//| El identificador de una posicion es el ticket de su orden.       |
//+------------------------------------------------------------------+
struct Registro
  {
   ulong  ticket;         // la orden que la abre
   bool   abierta;        // ya es una posicion
   int    orden;          // indice de la orden del grafo
   double sentido;
   double dist_stop;      // 0 = sin stop
   double pct_stop;       // si es > 0, el stop se mide en % del precio de llenado
   double dist_objetivo;  // 0 = sin objetivo
   double r_objetivo;     // si es > 0, el objetivo se mide en R
   double dist_r;         // la distancia real al stop, desde el llenado
   bool   limite;
   int    barra;          // barra en que se coloco o se lleno
   long   dia;
   long   minuto;         // minuto del llenado
   ulong  par;            // la otra pata del OCO
   bool   hecho_be;
   bool   hecho_parcial;
   bool   cerrar;         // senal contraria que aun no se ha podido ejecutar
   int    intentos;       // ticks esperando a que aparezca la posicion de una orden llenada
   bool   borrar;
  };
Registro reg[];

//+------------------------------------------------------------------+
//| Un valor de indicador sin calcular no cuenta: ni cruza ni compara |
//+------------------------------------------------------------------+
bool Valido(const double x)
  {
   return x != EMPTY_VALUE && MathIsValidNumber(x);
  }

//+------------------------------------------------------------------+
//| El dia del broker es el del servidor                             |
//+------------------------------------------------------------------+
long DiaDe(const datetime t)
  {
   return (long)t / 86400;
  }

//+------------------------------------------------------------------+
//| Con el mercado cerrado no se puede hacer nada. La sesion se mira |
//| una vez por minuto.                                              |
//+------------------------------------------------------------------+
bool MercadoAbierto()
  {
   static long minuto_visto = -1;
   static bool abierto = false;
   long ahora = (long)TimeCurrent();
   if(ahora / 60 == minuto_visto)
      return abierto;
   minuto_visto = ahora / 60;
   abierto = false;
   MqlDateTime h;
   TimeToStruct((datetime)ahora, h);
   long segundo = ahora % 86400;
   datetime desde, hasta;
   for(int s = 0; SymbolInfoSessionTrade(_Symbol, (ENUM_DAY_OF_WEEK)h.day_of_week, s, desde, hasta); s++)
      if(segundo >= (long)desde && segundo < (long)hasta)
         abierto = true;
   return abierto;
  }

//+------------------------------------------------------------------+
//| a <operador> b; falso si alguno falta                            |
//+------------------------------------------------------------------+
bool Comparar(const double a, const string operador, const double b)
  {
   if(!Valido(a) || !Valido(b))
      return false;
   if(operador == ">")
      return a > b;
   if(operador == "<")
      return a < b;
   if(operador == ">=")
      return a >= b;
   if(operador == "<=")
      return a <= b;
   if(operador == "==")
      return a == b;
   return a != b;
  }

//+------------------------------------------------------------------+
//| Un precio de las barras cerradas                                 |
//+------------------------------------------------------------------+
bool CopiarPrecio(const string puerto, double &destino[])
  {
   int n = FORJA_PROFUNDIDAD;
   if(puerto == "close")
      return CopyClose(_Symbol, FORJA_TF, 1, n, destino) >= n;
   if(puerto == "open")
      return CopyOpen(_Symbol, FORJA_TF, 1, n, destino) >= n;
   if(puerto == "high")
      return CopyHigh(_Symbol, FORJA_TF, 1, n, destino) >= n;
   if(puerto == "low")
      return CopyLow(_Symbol, FORJA_TF, 1, n, destino) >= n;
   double h[], l[], c[];
   ArraySetAsSeries(h, true);
   ArraySetAsSeries(l, true);
   ArraySetAsSeries(c, true);
   if(CopyHigh(_Symbol, FORJA_TF, 1, n, h) < n || CopyLow(_Symbol, FORJA_TF, 1, n, l) < n
      || CopyClose(_Symbol, FORJA_TF, 1, n, c) < n)
      return false;
   ArrayResize(destino, n);
   for(int i = 0; i < n; i++)
      destino[i] = puerto == "tipico" ? (h[i] + l[i] + c[i]) / 3.0 : (h[i] + l[i]) / 2.0;
   return true;
  }

//+------------------------------------------------------------------+
//| Posiciones y pendientes de una orden: un OCO cuenta una vez      |
//+------------------------------------------------------------------+
int Ocupacion(const int orden)
  {
   int posiciones = 0, sueltas = 0, patas = 0;
   for(int i = 0; i < ArraySize(reg); i++)
     {
      if(reg[i].orden != orden || reg[i].borrar)
         continue;
      if(reg[i].abierta)
         posiciones++;
      else
         if(reg[i].par == 0)
            sueltas++;
         else
            patas++;
     }
   return posiciones + sueltas + patas / 2;
  }

//+------------------------------------------------------------------+
//| Al paso del simbolo, hacia abajo, y sin pasar del maximo. 0 si no |
//| llega al minimo: la orden no se envia, como en el motor.         |
//+------------------------------------------------------------------+
double NormalizarLote(const double lotes)
  {
   double paso = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double minimo = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maximo = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double l = MathFloor(lotes / paso + 1e-9) * paso;
   if(l < minimo - 1e-12)
     {
      PrintFormat("Forja: lote %.4f por debajo del minimo %.4f", l, minimo);
      return 0.0;
     }
   return MathMin(l, maximo);
  }

//+------------------------------------------------------------------+
//| Tamano tal que el stop cueste ese dinero                         |
//+------------------------------------------------------------------+
double LotesPorRiesgo(const double dinero, const double dist)
  {
   double valor = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE) / SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(dist <= 0.0 || valor <= 0.0)
      return 0.0;
   return dinero / (dist * valor);
  }

//+------------------------------------------------------------------+
//| El stop, con el nivel minimo de stops del broker                 |
//+------------------------------------------------------------------+
double AjustarStop(const double dist)
  {
   double minimo = (double)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   return dist > 0.0 && dist < minimo ? minimo : dist;
  }

void Anotar(const ulong ticket, const int orden, const double sentido, const double dist_stop,
            const double pct_stop, const double dist_objetivo, const double r_objetivo, const bool limite, const ulong par)
  {
   int n = ArraySize(reg);
   ArrayResize(reg, n + 1, 64);
   ZeroMemory(reg[n]);
   reg[n].ticket = ticket;
   reg[n].orden = orden;
   reg[n].sentido = sentido;
   reg[n].dist_stop = dist_stop;
   reg[n].pct_stop = pct_stop;
   reg[n].dist_objetivo = dist_objetivo;
   reg[n].r_objetivo = r_objetivo;
   reg[n].limite = limite;
   reg[n].barra = forja_barra;
   reg[n].dia = DiaDe(TimeCurrent());
   reg[n].par = par;
  }

//+------------------------------------------------------------------+
//| Entrada a mercado, en la apertura de la barra siguiente a la que |
//| decidio. El stop y el objetivo se miden desde el precio de       |
//| entrada, con el nivel minimo de stops del broker.                |
//+------------------------------------------------------------------+
bool EntrarMercado(const int orden, const double sentido, const double dist_stop, const double pct_stop,
                   const double dist_objetivo, const double r_objetivo, const double lotes_pedidos, const string comentario)
  {
   double lotes = NormalizarLote(lotes_pedidos);
   if(lotes <= 0.0)
      return false;
   ENUM_ORDER_TYPE tipo = sentido > 0.0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   comercio.SetExpertMagicNumber((ulong)(ForjaMagico + orden));
   for(int intento = 0; intento < 3; intento++)
     {
      double precio = SymbolInfoDouble(_Symbol, sentido > 0.0 ? SYMBOL_ASK : SYMBOL_BID);
      double margen = 0.0;
      if(!OrderCalcMargin(tipo, _Symbol, lotes, precio, margen) || margen > AccountInfoDouble(ACCOUNT_MARGIN_FREE))
        {
         PrintFormat("Forja: margen insuficiente para %.2f lotes (%.2f)", lotes, margen);
         return false;
        }
      double dist = AjustarStop(pct_stop > 0.0 ? pct_stop / 100.0 * precio : dist_stop);
      double hasta = r_objetivo > 0.0 ? r_objetivo * dist : dist_objetivo;
      double sl = dist > 0.0 ? NormalizeDouble(precio - sentido * dist, _Digits) : 0.0;
      double tp = hasta > 0.0 ? NormalizeDouble(precio + sentido * hasta, _Digits) : 0.0;
      bool enviada = sentido > 0.0 ? comercio.Buy(lotes, _Symbol, 0.0, sl, tp, comentario)
                                   : comercio.Sell(lotes, _Symbol, 0.0, sl, tp, comentario);
      uint codigo = comercio.ResultRetcode();
      if(enviada && (codigo == TRADE_RETCODE_DONE || codigo == TRADE_RETCODE_DONE_PARTIAL || codigo == TRADE_RETCODE_PLACED))
        {
         Anotar(comercio.ResultOrder(), orden, sentido, dist_stop, pct_stop, dist_objetivo, r_objetivo, false, 0);
         return true;
        }
      PrintFormat("Forja: orden rechazada (%u): %s", codigo, comercio.ResultRetcodeDescription());
      // Tras un fallo de conexion no se reintenta: la orden pudo llegar, y se duplicaria.
      if(codigo != TRADE_RETCODE_REQUOTE && codigo != TRADE_RETCODE_PRICE_CHANGED && codigo != TRADE_RETCODE_PRICE_OFF)
         return false;
      Sleep(200);
     }
   return false;
  }

//+------------------------------------------------------------------+
//| Una orden pendiente. El stop y el objetivo se ponen respecto al  |
//| nivel y se corrigen con el precio real al llenarse.              |
//+------------------------------------------------------------------+
ulong Colocar(const int orden, const double sentido, const bool es_stop, const double nivel, const double dist_stop,
              const double pct_stop, const double dist_objetivo, const double r_objetivo, const double lotes_pedidos, const string comentario)
  {
   double lotes = NormalizarLote(lotes_pedidos);
   if(lotes <= 0.0)
      return 0;
   double precio = NormalizeDouble(nivel, _Digits);
   double dist = AjustarStop(pct_stop > 0.0 ? pct_stop / 100.0 * precio : dist_stop);
   double hasta = r_objetivo > 0.0 ? r_objetivo * dist : dist_objetivo;
   double sl = dist > 0.0 ? NormalizeDouble(precio - sentido * dist, _Digits) : 0.0;
   double tp = hasta > 0.0 ? NormalizeDouble(precio + sentido * hasta, _Digits) : 0.0;
   comercio.SetExpertMagicNumber((ulong)(ForjaMagico + orden));
   bool enviada;
   if(sentido > 0.0)
      enviada = es_stop ? comercio.BuyStop(lotes, precio, _Symbol, sl, tp, ORDER_TIME_GTC, 0, comentario)
                        : comercio.BuyLimit(lotes, precio, _Symbol, sl, tp, ORDER_TIME_GTC, 0, comentario);
   else
      enviada = es_stop ? comercio.SellStop(lotes, precio, _Symbol, sl, tp, ORDER_TIME_GTC, 0, comentario)
                        : comercio.SellLimit(lotes, precio, _Symbol, sl, tp, ORDER_TIME_GTC, 0, comentario);
   if(!enviada || (comercio.ResultRetcode() != TRADE_RETCODE_DONE && comercio.ResultRetcode() != TRADE_RETCODE_PLACED))
     {
      PrintFormat("Forja: pendiente rechazada (%u): %s", comercio.ResultRetcode(), comercio.ResultRetcodeDescription());
      return 0;
     }
   ulong ticket = comercio.ResultOrder();
   Anotar(ticket, orden, sentido, dist_stop, pct_stop, dist_objetivo, r_objetivo, !es_stop, 0);
   return ticket;
  }

//+------------------------------------------------------------------+
//| Las ordenes pendientes de una senal. Un nivel ya superado se     |
//| llena a mercado, como el motor en la apertura de la barra.       |
//+------------------------------------------------------------------+
void Pendientes(const int orden, const string direccion, const bool es_stop, const string oco_ambiguo, const double nivel_largo,
                const double nivel_corto, const double dist_stop, const double pct_stop, const double dist_objetivo,
                const double r_objetivo, const double lotes, const string comentario)
  {
   bool quiere_largo = direccion != "corto" && Valido(nivel_largo);
   bool quiere_corto = direccion != "largo" && Valido(nivel_corto);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   bool toca_largo = quiere_largo && (es_stop ? ask >= nivel_largo : ask <= nivel_largo);
   bool toca_corto = quiere_corto && (es_stop ? bid <= nivel_corto : bid >= nivel_corto);
   if(toca_largo && toca_corto)
     {
      if(oco_ambiguo == "descartar")
         return;
      toca_largo = oco_ambiguo == "largo";
      toca_corto = !toca_largo;
     }
   if(toca_largo || toca_corto)
     {
      EntrarMercado(orden, toca_largo ? 1.0 : -1.0, dist_stop, pct_stop, dist_objetivo, r_objetivo, lotes, comentario);
      return;
     }
   ulong largo = quiere_largo ? Colocar(orden, 1.0, es_stop, nivel_largo, dist_stop, pct_stop, dist_objetivo, r_objetivo, lotes, comentario) : 0;
   ulong corto = quiere_corto ? Colocar(orden, -1.0, es_stop, nivel_corto, dist_stop, pct_stop, dist_objetivo, r_objetivo, lotes, comentario) : 0;
   if(largo != 0 && corto != 0)
     {
      for(int i = 0; i < ArraySize(reg); i++)
        {
         if(reg[i].ticket == largo)
            reg[i].par = corto;
         if(reg[i].ticket == corto)
            reg[i].par = largo;
        }
     }
  }

//+------------------------------------------------------------------+
//| Con un OCO, cae la otra pata. Si no se puede, se insiste en cada |
//| tick: viva podria abrir el lado contrario.                       |
//+------------------------------------------------------------------+
void BorrarPendiente(const ulong ticket);

void AtenderOco(const int i)
  {
   ulong otra = reg[i].par;
   for(int j = 0; j < ArraySize(reg); j++)
     {
      if(reg[j].ticket != otra || reg[j].borrar)
         continue;
      if(reg[j].abierta)
         break;
      BorrarPendiente(otra);
      return;
     }
   reg[i].par = 0;
  }

void BorrarPendiente(const ulong ticket)
  {
   for(int i = 0; i < ArraySize(reg); i++)
     {
      if(reg[i].ticket == ticket && !reg[i].abierta && !reg[i].borrar && comercio.OrderDelete(ticket))
         reg[i].borrar = true;  // si no se pudo, se reintenta en el tick siguiente
     }
  }

//+------------------------------------------------------------------+
//| Las pendientes que caducan, antes que nada                       |
//+------------------------------------------------------------------+
void CancelarCaducadas()
  {
   long hoy = DiaDe(TimeCurrent());
   for(int i = 0; i < ArraySize(reg); i++)
     {
      if(reg[i].abierta || reg[i].borrar)
         continue;
      bool caduca = false;
      if(caduca)
         BorrarPendiente(reg[i].ticket);
     }
  }

void CerrarPosicion(const int i, const string motivo)
  {
   if(!comercio.PositionClose(reg[i].ticket, (ulong)ForjaDeslizamiento))
      PrintFormat("Forja: no se cierra la posicion (%s, %u)", motivo, comercio.ResultRetcode());
  }

//+------------------------------------------------------------------+
//| Interruptor de Forja (plan de la fase 7, seccion 5): si existe   |
//| Common\Files\Forja\parar_<id>.txt, el EA cierra lo suyo y no     |
//| abre nada hasta que se borre. Solo fuera del tester.             |
//+------------------------------------------------------------------+
bool ForjaParada()
  {
   static datetime visto = 0;
   static bool parada = false;
   if(MQLInfoInteger(MQL_TESTER))
      return false;
   datetime ahora = TimeLocal();
   if(ahora != visto)
     {
      visto = ahora;
      bool antes = parada;
      parada = FileIsExist("Forja\\parar_ref-40-lstm.txt", FILE_COMMON);
      if(parada != antes)
         Print(parada ? "Forja: interruptor activado: se cierra lo abierto y no se abre nada"
                      : "Forja: interruptor retirado: vuelve a operar");
     }
   return parada;
  }

void CerrarPorParada()
  {
   for(int i = 0; i < ArraySize(reg); i++)
     {
      if(reg[i].borrar)
         continue;
      if(reg[i].abierta)
         CerrarPosicion(i, "interruptor");
      else
         BorrarPendiente(reg[i].ticket);
     }
  }

//+------------------------------------------------------------------+
//| Salidas en la apertura: tiempo, viernes y senal contraria. Nunca |
//| en la misma barra base en que se abrio.                          |
//+------------------------------------------------------------------+
void SalidasEnApertura(const bool barra_nueva)
  {
   datetime ahora = TimeCurrent();
   MqlDateTime hora;
   TimeToStruct(ahora, hora);
   for(int i = 0; i < ArraySize(reg); i++)
     {
      if(!reg[i].abierta || reg[i].borrar || (long)ahora / 60 <= reg[i].minuto)
         continue;
     }
  }

//+------------------------------------------------------------------+
//| Pasa a posicion lo que se ha llenado: el stop y el objetivo salen |
//| del precio real. Con un OCO, cae la otra pata. Lo cerrado se olvida. |
//+------------------------------------------------------------------+
void ComprobarLlenados()
  {
   for(int i = 0; i < ArraySize(reg); i++)
     {
      if(reg[i].borrar)
         continue;
      if(reg[i].abierta)
        {
         if(!PositionSelectByTicket(reg[i].ticket))
            reg[i].borrar = true;
         else
            if(reg[i].par != 0)
               AtenderOco(i);
         continue;
        }
      if(PositionSelectByTicket(reg[i].ticket))
        {
         double entrada = PositionGetDouble(POSITION_PRICE_OPEN);
         reg[i].abierta = true;
         reg[i].barra = forja_barra;
         reg[i].dia = DiaDe(TimeCurrent());
         reg[i].minuto = (long)TimeCurrent() / 60;
         double dist = AjustarStop(reg[i].pct_stop > 0.0 ? reg[i].pct_stop / 100.0 * entrada : reg[i].dist_stop);
         double hasta = reg[i].r_objetivo > 0.0 ? reg[i].r_objetivo * dist : reg[i].dist_objetivo;
         reg[i].dist_r = dist;
         double sl = dist > 0.0 ? NormalizeDouble(entrada - reg[i].sentido * dist, _Digits) : 0.0;
         double tp = hasta > 0.0 ? NormalizeDouble(entrada + reg[i].sentido * hasta, _Digits) : 0.0;
         if(MathAbs(sl - PositionGetDouble(POSITION_SL)) >= _Point / 2.0 || MathAbs(tp - PositionGetDouble(POSITION_TP)) >= _Point / 2.0)
            comercio.PositionModify(reg[i].ticket, sl, tp);
         if(reg[i].par != 0)
            AtenderOco(i);
         continue;
        }
      if(OrderSelect(reg[i].ticket))
         continue;  // sigue pendiente
      // Ya no esta activa. Si se cancelo, se olvida. Si se lleno, en vivo la posicion puede tardar
      // en aparecer: se espera, para no dejarla sin gestion ni sin contar.
      if(HistoryOrderSelect(reg[i].ticket))
        {
         long estado = HistoryOrderGetInteger(reg[i].ticket, ORDER_STATE);
         if(estado == ORDER_STATE_CANCELED || estado == ORDER_STATE_REJECTED || estado == ORDER_STATE_EXPIRED)
           {
            reg[i].borrar = true;
            continue;
           }
        }
      reg[i].intentos++;
      if(reg[i].intentos > 200)
         reg[i].borrar = true;
     }
   int vivos = 0;
   for(int i = 0; i < ArraySize(reg); i++)
     {
      if(reg[i].borrar)
         continue;
      if(i != vivos)
         reg[vivos] = reg[i];
      vivos++;
     }
   ArrayResize(reg, vivos, 64);
  }

//+------------------------------------------------------------------+
//| Las series, en orden: false si aun no hay barras suficientes     |
//+------------------------------------------------------------------+
bool CalcularSeries()
  {
   if(CopyTime(_Symbol, FORJA_TF, 1, FORJA_PROFUNDIDAD, t_barra) < FORJA_PROFUNDIDAD)
      return false;
   if(!CopiarPrecio("close", s_precio_close))
      return false;
   ArrayInitialize(s_baja_limite_valor, baja_limite_valor);
   // patr: percentil del ATR entre los de la ventana
   if(CopyBuffer(h_patr, 0, 1, FORJA_PROFUNDIDAD, atr_patr) < FORJA_PROFUNDIDAD)
      return false;
   for(int i = 0; i < FORJA_PROFUNDIDAD; i++)
     {
      s_patr_valor[i] = EMPTY_VALUE;
      if(i + patr_ventana - 1 >= FORJA_PROFUNDIDAD || !Valido(atr_patr[i]))
         continue;
      int cuenta = 0;
      bool ok = true;
      for(int j = i; j < i + patr_ventana && ok; j++)
        {
         if(!Valido(atr_patr[j]))
            ok = false;
         else if(atr_patr[j] - atr_patr[i] <= 1e-9 * MathAbs(atr_patr[i]))  // empate, como el motor
            cuenta++;
        }
      if(ok)
         s_patr_valor[i] = 100.0 * cuenta / patr_ventana;
     }
   // roc: (x - x hace N) / x hace N * 100; sin dato, EMPTY_VALUE
   for(int i = 0; i < FORJA_PROFUNDIDAD; i++)
     {
      int k = i + roc_periodo;
      double x = s_precio_close[i];
      double antes = k < FORJA_PROFUNDIDAD ? s_precio_close[k] : EMPTY_VALUE;
      s_roc_valor[i] = Valido(x) && Valido(antes) && antes != 0.0 ? (x - antes) * 100.0 / antes : EMPTY_VALUE;
     }
   if(CopyBuffer(h_rsi, 0, 1, FORJA_PROFUNDIDAD, s_rsi_valor) < FORJA_PROFUNDIDAD)
      return false;
   if(CopyBuffer(h_wpr, 0, 1, FORJA_PROFUNDIDAD, s_wpr_valor) < FORJA_PROFUNDIDAD)
      return false;
   // lstm: probabilidad de subida del LSTM congelado
     {
      matrixf entrada(16, 4);
      vectorf salida(1);
      for(int i = 0; i < FORJA_PROFUNDIDAD; i++)
        {
         s_lstm_probabilidad[i] = EMPTY_VALUE;
         s_lstm_senal[i] = 0.0;
         if(i + 16 - 1 >= FORJA_PROFUNDIDAD)
            continue;
         bool ok = true;
         for(int j = 0; j < 16 && ok; j++)
           {
            int s = i + 16 - 1 - j;  // j = 0: la mas antigua
            if(!Valido(s_rsi_valor[s]))
               ok = false;
            entrada[j][0] = (float)s_rsi_valor[s];
            if(!Valido(s_roc_valor[s]))
               ok = false;
            entrada[j][1] = (float)s_roc_valor[s];
            if(!Valido(s_patr_valor[s]))
               ok = false;
            entrada[j][2] = (float)s_patr_valor[s];
            if(!Valido(s_wpr_valor[s]))
               ok = false;
            entrada[j][3] = (float)s_wpr_valor[s];
           }
         if(!ok)
            continue;
         if(!OnnxRun(onnx_lstm, ONNX_NO_CONVERSION, entrada, salida))
           {
            PrintFormat("Forja: el LSTM lstm no se pudo ejecutar (%d)", GetLastError());
            return false;
           }
         double p = (double)salida[0];
         s_lstm_probabilidad[i] = p;
         s_lstm_senal[i] = p > lstm_umbral ? 1.0 : 0.0;
        }
     }
   // entra_compra: la primera barra de cada dia con la senal cierta, de la mas antigua a la mas nueva
   {
    long visto = -1;
    for(int i = FORJA_PROFUNDIDAD - 1; i >= 0; i--)
      {
       s_entra_compra_evento[i] = 0.0;
       if(s_lstm_senal[i] != 0.0 && DiaDe(t_barra[i]) != visto)
         {
          s_entra_compra_evento[i] = 1.0;
          visto = DiaDe(t_barra[i]);
         }
      }
   }
   // venta_ia: a <operador> b; falso si alguno falta
   for(int i = 0; i < FORJA_PROFUNDIDAD; i++)
      s_venta_ia_senal[i] = Comparar(s_lstm_probabilidad[i], venta_ia_operador, s_baja_limite_valor[i]) ? 1.0 : 0.0;
   // entra_venta: la primera barra de cada dia con la senal cierta, de la mas antigua a la mas nueva
   {
    long visto = -1;
    for(int i = FORJA_PROFUNDIDAD - 1; i >= 0; i--)
      {
       s_entra_venta_evento[i] = 0.0;
       if(s_venta_ia_senal[i] != 0.0 && DiaDe(t_barra[i]) != visto)
         {
          s_entra_venta_evento[i] = 1.0;
          visto = DiaDe(t_barra[i]);
         }
      }
   }
   if(CopyBuffer(h_stop_compra, 0, 1, 1, s_stop_compra_atr) < 1)
      return false;
   if(CopyBuffer(h_stop_venta, 0, 1, 1, s_stop_venta_atr) < 1)
      return false;
   return true;
  }

//+------------------------------------------------------------------+
//| Las entradas de cada orden, con la ultima barra cerrada          |
//+------------------------------------------------------------------+
void Entradas()
  {
   double dist_stop, pct_stop, dist_objetivo, r_objetivo, dist, entrada;
   // compra
   if(s_entra_compra_evento[0] != 0.0 && Ocupacion(0) < 1)
     {
      entrada = SymbolInfoDouble(_Symbol, compra_direccion == "largo" ? SYMBOL_ASK : SYMBOL_BID);
      dist_stop = (Valido(s_stop_compra_atr[0]) && s_stop_compra_atr[0] > 0.0 ? stop_compra_multiplo * s_stop_compra_atr[0] : -1.0);
      pct_stop = 0.0;
      dist = AjustarStop(dist_stop);
      dist_objetivo = 0.0;
      r_objetivo = objetivo_compra_multiplo;
      if(dist_stop >= 0.0 && dist_objetivo >= 0.0)  // sin el stop o el objetivo pedidos no se entra
        {
         EntrarMercado(0, compra_direccion == "largo" ? 1.0 : -1.0, dist_stop, pct_stop, dist_objetivo, r_objetivo,
                       riesgo_compra_lotes, "Forja compra");
        }
     }
   // venta
   if(s_entra_venta_evento[0] != 0.0 && Ocupacion(1) < 1)
     {
      entrada = SymbolInfoDouble(_Symbol, venta_direccion == "largo" ? SYMBOL_ASK : SYMBOL_BID);
      dist_stop = (Valido(s_stop_venta_atr[0]) && s_stop_venta_atr[0] > 0.0 ? stop_venta_multiplo * s_stop_venta_atr[0] : -1.0);
      pct_stop = 0.0;
      dist = AjustarStop(dist_stop);
      dist_objetivo = 0.0;
      r_objetivo = objetivo_venta_multiplo;
      if(dist_stop >= 0.0 && dist_objetivo >= 0.0)  // sin el stop o el objetivo pedidos no se entra
        {
         EntrarMercado(1, venta_direccion == "largo" ? 1.0 : -1.0, dist_stop, pct_stop, dist_objetivo, r_objetivo,
                       riesgo_venta_lotes, "Forja venta");
        }
     }
  }

//+------------------------------------------------------------------+
//| Tras reiniciar el EA, recupera lo suyo: sin esto contaria 0      |
//| posiciones, volveria a entrar y dejaria las otras sin gestion.   |
//| El R sale del stop actual; si ya esta en beneficio, el breakeven |
//| y el parcial se dan por hechos.                                  |
//+------------------------------------------------------------------+
void Recuperar()
  {
   for(int p = PositionsTotal() - 1; p >= 0; p--)
     {
      ulong t = PositionGetTicket(p);
      long magico = PositionGetInteger(POSITION_MAGIC);
      if(t == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol || magico < ForjaMagico || magico >= ForjaMagico + 2)
         continue;
      double d = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1.0 : -1.0;
      double entrada = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl = PositionGetDouble(POSITION_SL);
      double tp = PositionGetDouble(POSITION_TP);
      datetime abierta = (datetime)PositionGetInteger(POSITION_TIME);
      Anotar(t, (int)(magico - ForjaMagico), d, sl > 0.0 ? MathAbs(entrada - sl) : 0.0, 0.0, tp > 0.0 ? MathAbs(tp - entrada) : 0.0, 0.0, false, 0);
      int n = ArraySize(reg) - 1;
      reg[n].abierta = true;
      reg[n].dist_r = reg[n].dist_stop;
      reg[n].barra = -MathMax(iBarShift(_Symbol, FORJA_TF, abierta, false), 0);
      reg[n].dia = DiaDe(abierta);
      reg[n].minuto = (long)abierta / 60;
      reg[n].hecho_be = sl > 0.0 && d * (sl - entrada) >= 0.0;
      reg[n].hecho_parcial = reg[n].hecho_be;
     }
   for(int o = OrdersTotal() - 1; o >= 0; o--)
     {
      ulong t = OrderGetTicket(o);
      long magico = OrderGetInteger(ORDER_MAGIC);
      if(t == 0 || OrderGetString(ORDER_SYMBOL) != _Symbol || magico < ForjaMagico || magico >= ForjaMagico + 2)
         continue;
      long tipo = OrderGetInteger(ORDER_TYPE);
      double d = (tipo == ORDER_TYPE_BUY_STOP || tipo == ORDER_TYPE_BUY_LIMIT) ? 1.0 : -1.0;
      double nivel = OrderGetDouble(ORDER_PRICE_OPEN);
      double sl = OrderGetDouble(ORDER_SL);
      double tp = OrderGetDouble(ORDER_TP);
      datetime puesta = (datetime)OrderGetInteger(ORDER_TIME_SETUP);
      Anotar(t, (int)(magico - ForjaMagico), d, sl > 0.0 ? MathAbs(nivel - sl) : 0.0, 0.0, tp > 0.0 ? MathAbs(tp - nivel) : 0.0, 0.0,
             tipo == ORDER_TYPE_BUY_LIMIT || tipo == ORDER_TYPE_SELL_LIMIT, 0);
      int n = ArraySize(reg) - 1;
      reg[n].barra = -MathMax(iBarShift(_Symbol, FORJA_TF, puesta, false), 0);
      reg[n].dia = DiaDe(puesta);
     }
   // Dos pendientes de la misma orden y de lados contrarios son un OCO.
   for(int i = 0; i < ArraySize(reg); i++)
      for(int j = i + 1; j < ArraySize(reg); j++)
         if(!reg[i].abierta && !reg[j].abierta && reg[i].orden == reg[j].orden && reg[i].sentido != reg[j].sentido)
           {
            reg[i].par = reg[j].ticket;
            reg[j].par = reg[i].ticket;
           }
  }

int OnInit()
  {
   FORJA_PROFUNDIDAD += lstm_secuencia;
   FORJA_PROFUNDIDAD += patr_ventana;
   FORJA_PROFUNDIDAD += roc_periodo;
   if(FORJA_PROFUNDIDAD < 1 || SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP) <= 0.0)
      return INIT_FAILED;
   if((ENUM_ACCOUNT_MARGIN_MODE)AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
     {
      Print("Forja: este EA necesita una cuenta en modo hedging");
      return INIT_FAILED;
     }
   ArraySetAsSeries(t_barra, true);
   s_vacio[0] = EMPTY_VALUE;
   ArraySetAsSeries(s_baja_limite_valor, true);
   ArraySetAsSeries(s_entra_compra_evento, true);
   ArraySetAsSeries(s_entra_venta_evento, true);
   ArraySetAsSeries(s_lstm_probabilidad, true);
   ArraySetAsSeries(s_lstm_senal, true);
   ArraySetAsSeries(s_patr_valor, true);
   ArraySetAsSeries(s_precio_close, true);
   ArraySetAsSeries(s_roc_valor, true);
   ArraySetAsSeries(s_rsi_valor, true);
   ArraySetAsSeries(s_stop_compra_atr, true);
   ArraySetAsSeries(s_stop_venta_atr, true);
   ArraySetAsSeries(s_venta_ia_senal, true);
   ArraySetAsSeries(s_wpr_valor, true);
   ArrayResize(s_baja_limite_valor, FORJA_PROFUNDIDAD);
   ArrayResize(s_entra_compra_evento, FORJA_PROFUNDIDAD);
   ArrayResize(s_entra_venta_evento, FORJA_PROFUNDIDAD);
   ArrayResize(s_lstm_probabilidad, FORJA_PROFUNDIDAD);
   ArrayResize(s_lstm_senal, FORJA_PROFUNDIDAD);
   ArrayResize(s_patr_valor, FORJA_PROFUNDIDAD);
   ArrayResize(s_roc_valor, FORJA_PROFUNDIDAD);
   ArrayResize(s_rsi_valor, FORJA_PROFUNDIDAD);
   ArrayResize(s_stop_compra_atr, FORJA_PROFUNDIDAD);
   ArrayResize(s_stop_venta_atr, FORJA_PROFUNDIDAD);
   ArrayResize(s_venta_ia_senal, FORJA_PROFUNDIDAD);
   ArrayResize(s_wpr_valor, FORJA_PROFUNDIDAD);

   h_patr = iATR(_Symbol, FORJA_TF, patr_periodo_atr);
   if(h_patr == INVALID_HANDLE)
      return INIT_FAILED;
   ArraySetAsSeries(atr_patr, true);

   h_rsi = iRSI(_Symbol, FORJA_TF, rsi_periodo, PRICE_CLOSE);
   if(h_rsi == INVALID_HANDLE)
      return INIT_FAILED;
   h_wpr = iWPR(_Symbol, FORJA_TF, wpr_periodo);
   if(h_wpr == INVALID_HANDLE)
      return INIT_FAILED;
   onnx_lstm = OnnxCreateFromBuffer(modelo_lstm, ONNX_DEFAULT);
   if(onnx_lstm == INVALID_HANDLE)
     {
      PrintFormat("Forja: no se pudo cargar el LSTM lstm (%d)", GetLastError());
      return INIT_FAILED;
     }
     {
      const ulong forma_entrada[] = {1, 16, 4};
      const ulong forma_salida[] = {1, 1};
      if(!OnnxSetInputShape(onnx_lstm, 0, forma_entrada) || !OnnxSetOutputShape(onnx_lstm, 0, forma_salida))
        {
         PrintFormat("Forja: forma del LSTM lstm (%d)", GetLastError());
         return INIT_FAILED;
        }
     }



   h_stop_compra = iATR(_Symbol, FORJA_TF, stop_compra_periodo_atr);
   if(h_stop_compra == INVALID_HANDLE)
      return INIT_FAILED;
   h_stop_venta = iATR(_Symbol, FORJA_TF, stop_venta_periodo_atr);
   if(h_stop_venta == INVALID_HANDLE)
      return INIT_FAILED;
   comercio.SetTypeFillingBySymbol(_Symbol);
   comercio.SetDeviationInPoints((ulong)ForjaDeslizamiento);
   if(ForjaDiagnostico)
     {
      diagnostico = FileOpen("Forja\\diag_ref-40-lstm.csv", FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
      if(diagnostico == INVALID_HANDLE)
         return INIT_FAILED;
      FileWriteString(diagnostico, "tiempo_servidor,baja_limite.valor,entra_compra.evento,entra_venta.evento,lstm.probabilidad,lstm.senal,patr.valor,roc.valor,rsi.valor,venta_ia.senal,wpr.valor\n");
     }
   return INIT_SUCCEEDED;
  }

//+------------------------------------------------------------------+
//| El valor de cada nodo en la ultima barra cerrada                 |
//+------------------------------------------------------------------+
string ValorDiagnostico(const double x)
  {
   return Valido(x) ? DoubleToString(x, 10) : "nan";
  }

void VolcarDiagnostico()
  {
   string linea = IntegerToString((long)t_barra[0]);
   linea += "," + ValorDiagnostico(s_baja_limite_valor[0]);
   linea += "," + ValorDiagnostico(s_entra_compra_evento[0]);
   linea += "," + ValorDiagnostico(s_entra_venta_evento[0]);
   linea += "," + ValorDiagnostico(s_lstm_probabilidad[0]);
   linea += "," + ValorDiagnostico(s_lstm_senal[0]);
   linea += "," + ValorDiagnostico(s_patr_valor[0]);
   linea += "," + ValorDiagnostico(s_roc_valor[0]);
   linea += "," + ValorDiagnostico(s_rsi_valor[0]);
   linea += "," + ValorDiagnostico(s_venta_ia_senal[0]);
   linea += "," + ValorDiagnostico(s_wpr_valor[0]);
   FileWriteString(diagnostico, linea + "\n");
  }

//+------------------------------------------------------------------+
//| Las operaciones de este EA en Common\\Files\\Forja\\, para compararlas |
//| con el motor. Hora del servidor. Una posicion aun abierta no tiene |
//| salida: el tester la cierra despues.                             |
//+------------------------------------------------------------------+
void VolcarOperaciones()
  {
   if(!HistorySelect(0, TimeCurrent()))
      return;
   // En el tester, el de la paridad; en una cuenta, el del watchdog: uno por simbolo y cuenta.
   string nombre = MQLInfoInteger(MQL_TESTER) ? "Forja\\volcado_ref-40-lstm.csv"
                   : StringFormat("Forja\\vigilancia_ref-40-lstm_%s_%I64d.csv", _Symbol, AccountInfoInteger(ACCOUNT_LOGIN));
   int f = FileOpen(nombre, FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(f == INVALID_HANDLE)
     {
      PrintFormat("Forja: no se puede escribir el volcado (error %d)", GetLastError());
      return;
     }
   FileWriteString(f, "# forja volcado v1\n");
   FileWriteString(f, "# id=ref-40-lstm\n");
   FileWriteString(f, "# servidor=" + AccountInfoString(ACCOUNT_SERVER) + "\n");
   FileWriteString(f, "ticket,posicion,tiempo_servidor,tipo,entrada,lotes,precio,beneficio,comision,swap,magico,motivo\n");
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
     {
      ulong t = HistoryDealGetTicket(i);
      long magico = HistoryDealGetInteger(t, DEAL_MAGIC);
      long tipo = HistoryDealGetInteger(t, DEAL_TYPE);
      if(HistoryDealGetString(t, DEAL_SYMBOL) != _Symbol || magico < ForjaMagico || magico >= ForjaMagico + 2 || (tipo != DEAL_TYPE_BUY && tipo != DEAL_TYPE_SELL))
         continue;
      long entrada = HistoryDealGetInteger(t, DEAL_ENTRY);
      FileWriteString(f, StringFormat("%I64u,%I64d,%I64d,%s,%s,%s,%s,%s,%s,%s,%I64d,%s\n", t,
                                      HistoryDealGetInteger(t, DEAL_POSITION_ID),
                                      HistoryDealGetInteger(t, DEAL_TIME),
                                      tipo == DEAL_TYPE_BUY ? "buy" : "sell",
                                      entrada == DEAL_ENTRY_IN ? "in" : "out",
                                      DoubleToString(HistoryDealGetDouble(t, DEAL_VOLUME), 4),
                                      DoubleToString(HistoryDealGetDouble(t, DEAL_PRICE), _Digits),
                                      DoubleToString(HistoryDealGetDouble(t, DEAL_PROFIT), 2),
                                      DoubleToString(HistoryDealGetDouble(t, DEAL_COMMISSION), 2),
                                      DoubleToString(HistoryDealGetDouble(t, DEAL_SWAP), 2),
                                      magico,
                                      EnumToString((ENUM_DEAL_REASON)HistoryDealGetInteger(t, DEAL_REASON))));
     }
   FileClose(f);
  }

void OnDeinit(const int motivo)
  {
   if(ForjaVolcado)
      VolcarOperaciones();
   if(diagnostico != INVALID_HANDLE)
      FileClose(diagnostico);

   IndicatorRelease(h_patr);

   IndicatorRelease(h_rsi);
   IndicatorRelease(h_wpr);
   OnnxRelease(onnx_lstm);



   IndicatorRelease(h_stop_compra);
   IndicatorRelease(h_stop_venta);
  }

//+------------------------------------------------------------------+
//| Arranca en el primer tick, no al iniciarse: tras una caida, en   |
//| OnInit la lista de posiciones y el historial aun pueden estar    |
//| atrasados. La barra en curso ya se decidio, o empieza a mitad.   |
//+------------------------------------------------------------------+
bool Arrancar(const datetime barra)
  {
   static int ticks = 0;
   long periodo = PeriodSeconds(FORJA_TF);
   datetime actual = (datetime)((long)TimeCurrent() / periodo * periodo);
   ticks++;
   if(barra < actual && ticks < 100)
      return false;  // el historial aun no ha llegado a esta barra
   Recuperar();
   ultima_barra = actual;
   arrancado = true;
   return true;
  }

//+------------------------------------------------------------------+
//| Se decide una vez por barra, con barras cerradas: la senal es la |
//| del cierre de t y la orden sale en la apertura de t+1. El orden  |
//| es el del motor: caducar, salir en la apertura, trailing, entrar |
//| y, en cada tick, lo que pasa dentro de la barra.                 |
//+------------------------------------------------------------------+
void OnTick()
  {
   datetime barra = iTime(_Symbol, FORJA_TF, 0);
   if(!arrancado && !Arrancar(barra))
      return;
   bool barra_nueva = barra > ultima_barra && CalcularSeries();
   if(barra_nueva)
     {
      ultima_barra = barra;
      forja_barra++;
      if(ForjaDiagnostico)
         VolcarDiagnostico();
      if(ForjaVigilancia)
         VolcarOperaciones();  // para el watchdog de Forja: solo escribe, nunca opera
     }
   ComprobarLlenados();
   if(ForjaParada())  // el interruptor de Forja: antes que cualquier otra decision
     {
      CerrarPorParada();
      return;
     }
   if(!MercadoAbierto())
     {
      return;
     }
   CancelarCaducadas();
   SalidasEnApertura(barra_nueva);
   ComprobarLlenados();  // lo que acaba de salir ya no ocupa: se puede volver a entrar en esta barra
   if(barra_nueva)
     {
      if(ForjaSpreadMaximo > 0.0 && (double)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > ForjaSpreadMaximo)
         Print("Forja: spread por encima del maximo: no se opera en esta barra");
      else
         Entradas();
     }
   ComprobarLlenados();
  }
