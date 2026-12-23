// 情绪融合。真人演生气、要哭、害怕时，单看关键点读数很小，每个人又差很多，live.js 里「几个读数一起变强」的条件很少凑得齐。
// 这里把几路线索按「像这种情绪、不像平静」的对数几率加起来，再随时间累积：弱但一直在的线索会慢慢亮起来，一闪而过的不会。
//   脸形 geo     live.js 求出来的动作成数＋识别模型 52 个读数相对平静时的变化
//   外观 emo     看整张脸图像的情绪模型：8 类概率，可带效价/唤醒度和特征向量
//   声音 audio   响度、明亮度，可带哭/喊/笑三种声音事件的概率
//   教过 taught  用户自己每种表情保持约 2 秒，记下的个人样子
// 外观、声音、教过三路都没有时，所有输出严格等于 0，画面和没有这个模块时一样。
//
// 用法（全部只用过去的数据，不存画面和声音）
//   const E=makeEmotionFuse({names,order,geometryAlone:false})
//     names 动作名数组：face.act 传 live.js 的 w（数组）时要给，和 L.names 同一份；act 传「名字→成数」对象时不用给
//     order 情绪模型的类别顺序，用下面 CLASS 里的英文名；不给就按 CLASS 的顺序。缺的类别不写即可（七类模型没有 contempt）
//   E.calibrate()                         重新记平静脸，和 L.calibrate() 一起调。各路线索凑够平静的样本就自动结束；E.finishCalibrate() 可提前结束
//   E.observe({emo:{p,va:[效价,唤醒],emb},face:{act,bs,mat 或 head:[左右,俯仰,歪头] 度},audio:{db 或 level,bright,cry,shout,laugh},t})
//                                         每认完一帧调一次，t 是秒。哪一路这一帧没有新结果就不传；face 为 null 表示没看到脸
//   E.read(dt)                            每次刷新屏幕调，返回同一个对象：anger rage sad sob shock fear disgust joy smug shy（0–1，约 .5 以上算「是」）
//                                         confidence 把握，top 最像哪种，why:{geo,emo,audio,taught} 各路出了多少力（0–1，负数是在反对）
//   E.assist(actions)                     返回同一个对象「动作名→小增量」：把真做了但做得轻的表情往同一种表情的清楚版推一点。不碰张嘴、收圆、噘嘴、扯嘴、闭眼、舌头
//   E.teach(name,seconds=2)               开始记一种表情；E.teaching 看进度，E.lesson 看上一次结果 {name,ok,why}；E.untaught() 还没教的；E.forget(name)
//                                         同一种表情最多记三个样子；E.taught() 看各教了几个
//   E.save() / E.load(json)               个人样子存成一小段文字。里面只有平均数字，没有画面；含脸部特征，只该存在本机
// 通用的「说话、动嘴时特征往哪边变」，五个方向，每个 1280 维压成 8 位。从 GNM 合成头的说话和张嘴动作算出来，不含真人素材。听本人说过话以后就换成本人的
const TALKING=["jIR/gH16fqV7d8OCXoVugXl7gHCGh1aFK4F8gmGDe5SIfpF/d51/pX17hYOFcp6AfoR3fICBgIiPcnqAXIV/XXx+bolqc2qCfW+RjH93hqSJe3uHm32WjXx1fD8Bgt55iGObcJl8qX6IhYx1f3mHj310iIZ6gZRmh4R7folxiZ1skiB5coF2i3ZFdG6Fbnd+hIKDdoaDf3RKdIF7hnuEeXlsb4qFnH2HdoeOiX2AgoR/kn5+gXeWenx9jnOuoHt3ko6BfX+LfYh8gndxfqR3areDfouJZZV9f3Zmg4d4gnmQfFeHhI1+e4SHjnt6kH+BgH14f26GfYFpfYF/j3uCkoeKfYaCOHmHgoKGhX5aeZZxe4xxc4V0hXmAiVONmm9/joeBi2mUfIKPg3eKimeCe25ygoN1f36KhHCDjp5/eHF9eH1mb4OCknh3q1+LpHt7c4V7gIltd598aX18onlffnuPc2Z6dXiJhYaCgYuMcIRwNIiAZYFzcYGdeom7gH5xiIN8fHB9enh6gGCfgZmHcYaCgHGwhaKRd6C1f4GCfXeLknmIgnR2fIaAfIZ1X4yBnHmef3x6ZVpsh3x+kIScfXh5dVF+folNl4l/hYGRgo+MhJFxcoKFf4R9iYN3f4aCgsJxfIGDfaaCf2Z9a2CQdY5thn5xb5R+iXiFh6R/gXiBdZJ/koFqeml/eJSCepSCkn6AeYF+g5WKe5J7bnmBZXxnfn2WiHWMgIGEg3+Lbnmom4pflIF4Mp55eXOGfIWeioi5cYiegHZ+g5CIn32MfoF7jY+Den2KaJeFdZWHfXWoj5VrhH6Gk4Wujn11eXGEd3yFl4h5fHZ7iZudWoaHk3lvfIR5inSoanqoeH90coSCOqOHhIqPfJV2S3iee4OOcI91h5ljgXxzfX1xg12BcoJflntqfndjhE90jYF/cIBwhJZ4gJaNfbRrmJ15fYS1e3h2oIZ8cn17iX6Ah4Z7qot9g39peXZmkn9ehYh0hI2HbJ+HgYJ1hJ6emXprf3mAdKKxmV17go6MfaWFm7uGlIWqb35+hX99gm6Jc4t9m3d5fop7fYZ/TW93gn2dbbNhhrpqiIeQgG5sr4N6hZ15hHhoaYN5jYmFh3R5goBxmHl7gXOMdmyUfYCQel+OfoONdoJ+fHprjY+Bh3WCfISBeq9/aJlxeY6HkK2ThX58eoKBd4KOgIatbpF6uXGOfGxmd4V9kHmMgIupgIRQbJyCfI5/eYmCd3Z3i5J3jnh1goRqhWZ7f2t4hT1+VoCLfYIynWyRc5R4gJN3WmJ5dYR4gn2WgGs0d3qLlISJxoF8gH6AfqOQh4VusIN5kXGPg26Bg32AqniAg5OBjYJthHd9gIN7c4eIdYFmn3yMxol5ZnVshoCCi4GAn4OBjpevd32Jh5KYiX5ze3lZf4d7iXFldYFrwoSCiYSAaoJ5d4qSbYF7gIWdhmODbnyCiHeYlKiWfH56iY+KgXdhfKx6hId2j3Z2hYiBc6Bjh4mSgXW7goyGjVqefX58WniKg318gYlxhXM2h4J7h5hrhHyDh4Vxgo93e4eAiHyAeXJwgGhziIyFUoS9eH+Rfm5/fZF1d3KSdHR3l4CJiHl1f4SBe6iuf4l2e4OIg5F2epNzdGp+hHOKoo2WlZGPkHl9e3Zsi52Ai3dWgopyf4GAjnd/dINveX+YaYx7d4h+f4ODi4uBfp0=", "iIV+hYSMi6t8uJmRYIWFlpKDhkqDgHqCaX+Pg3N8X2pch3iGY2p+ZoaEhHpyi1d/iIONjX5Uh4SHenmKhn5aSY2PkXuQmt1jfq19j3yIhZaMbomvio10n3+OPZJVjXOEeVtXkop7aH5ujGuDf5uAhYZ5boOQXYWJdnywgnGLZ3F+fYCLk4eJk7DGsouEhqW5hYWEiZyFhahXXY2Pi6l4koTMZJl8YJyGajGTgnmbcnR6ypuUgKNxhoF/i4J7inyIY3SJhHhvg3GBZ36Bd4CriIB/kGmAdWCKgZBehmyXcn52j2qJhJp+e3ygd3WNinV2fXK5U4tudYKifX1ghHxkaKp8oY6PXnyHe4R6f4JTg6OwkoSJfXtmmaN7fFNocmF6g51/gXF6gKx+hnlpeG+AgKR/j5CPf3FjgH1+sKp/gn52iYSRb359dX+LdH1lkaGUu7CEhYKjj8CJhX2gZXVjmquYZHeBbX58e3+IhIKdhoCJUImGWYN7x42UiHi0h5RxpIqJjYWZhoN5bKBVeHOWdJq1gWZqgWCLiU6Zh4yBeoeYo3hxiIiGg6Jwk4GYk1hwgIBshq58grJ6e4GJZYOMgpWfkGqUgawtg4iEhnCCjF+Wd4mtkIKDZ3yKjHV9e5eGj6Ftj4KRhWyFc3WCnkGFki1gi5eOmXt5e4lvgouHgHR/j3CZl5x5eZp+nIRYj3+Fl319hoynbHaRiGd5iIB9rX2kf5eSgqSBhHx9dYSzg5OVkYqK9HCMeWSmlHahe3edbpFsX3x2aLWGgbV+d45seoCSg2WSdIxdq46Ye4p5d1+uiZOKfItyg35ub4qWiLGAkX53fYqbXVdogHiYm3tvkZdzfnuIgYiDWo/CiIJ3mI10a2iTjoGEhKCTeoWPkJ2BhXh9j4+2jJdufo+efYtpjYOrUYGGh3R8g71xgICJfY19oJqHfKR/SS2FeVKAemuCi32KWoiQeo6LZLaMYHt3aW1/dIJ9t4qFh4SUhYV7fINpjXp+co2Lh2uxmHh6icx8Y4DRaUxfO496hJp0gXiCa3Fwm4GTkIR2dmRpkJp+a2qBiGp9jl6JY7K9h3OemHY+e2OacY+AbYhzfXOMaqF/i4mip4iLipV/anyDiICHY3OXgnOegoRseIOzhm59g3mNp458mn2HZJVtkcCEmoKxb6uIfpeIeYGAaGeSeJNkl3xJm4Bgn5SIg3+Oan6WjEdqnoOAdpiVgIF+h4ScjJiMfpV7gnmBhoeReIaPjZjIhYywh1KEdj+QhqhqcI6Ih4Jqcp1wfm94aJLed61KPIanooqKlEN2jHBzoZaMAYeVe2SBmY12jJWjZ3aVkY6cdW2NfouKnomDnW6bgn2CioF+gKCUkHx7eJB3jIaEh3WLaoppepRymXqGh3J/gpB0foiHdFWZa46Nl3u9hIeEblejnnuuoop6couKp4OAgpVepn95S3WKT5yDZY50eZhLiIp/jISEeplzhoyObJt/d2NoiHFUf1BzhoNrlmWBf2mEiqKWeZCliHaGhmmIdoV4f3FmeJKWi4WAlmh0hoJ/qYSIg4OAn4iPgHSHln97nIKCkoZ/UXdjdH6ki4p4iFwKlIODipdwdJuDhX2LVoaKhpSqf3yZj5N+jJuFbYyYikyMjYt/fGqLmoN+enSJdpFgf3KCnIlNgn6PfZJpX5eSi4l2cI6ibop2e392d4OITHZ2mWg=", "eXt+lIF4RY15gGltdHqNg3yDhXd+f4GAeXt4f3yEfXd0e4J8dpyReHl4b3+GinKGgIBtZXZbknWIgIh8iodvepFzhmtKiZd6mZJnRGR4Po6EZoGHi3h3fG57hISBiXJzgHdugnd8hHuTboB4d3R0h4xtb310Z199bYRhfYKUc3oue4ldiIFwdXx4iX6OfUuHjXyDhYV5f35ubmp7f3SJgZCWhZaAVm5uomp+fICBfKCEh4CCdHyGf3mBi3OMenKNbXd5fYByfpCDeX94d5CCh4GFh359ZI1tf3iMdp5/fISTd3N7kYCFeX+DgnpzkI6QiIiOqopnd39feW+lNox2nIgpeZd5fXRrdIOTcnZyf1F5f4x4nY5IaYGCfnKEcnZbnYWChz55cIl2fIFoRmt7eJRuhYCPepyZeYCQiYyGgYV6iIFwao+Fk4t3k25ug5F0PJqCh36Rg319hod8bHd2gIiDZHaHY3+XgJJzfomBgIuIaIV4gIGEkI5zlISQeY+KQXZnh2qGhaB8nFZlgmlXco2QfIyDaYRtdpOEgY9/enlDf3t/lXqFen6CdqSKjmx0eYJqgIp7g3R1joGBcm91eol5gHZ7enpfhI+Aan54aoJ6lGNwaXtxj4eHi7KSnGVtjZNweXuKemR/g5iPim+Cf2Nkf15tcmVuk4R5dpF/h4p8flByiYBqn32CgwF3f3WBiIGAj26RlGpej4aJkneBhZWSfoeCiKGBfoGUhmSAeYB8cIZtgYuCa29moIGJiJWAjX5XiXN9n2Z+fDR1b359fHeRg26BdIFrcXyGhXNrfpmtfHVbeIGBToN3a2WQf5CGYn1tZIZ0bXGJe4aGbYNmfYB8f399gI9pdJVoeYF4aH6CbYKUTIWAj4txiFh6gXKHcWx0gnw9jYppe39XhYaaenShsnp7eXqCgZRtk4B2c5Z8kpyEiXVcsWyJMIZ0kXuWe5OGeX99gIV1bnaKoZmFcYSAfXmVYHyGeHqNgX+EeZ2gaW9/aoKQa3+wl4KDgZR/iXqKd2Z7fYOOi4J9f210gY6AhG6CgnluhoFdc050cG6FYoJ0eFSCXJeZdXp2j3F2QmyLen57hXNfY6VyjYeWb5I+YXt2cWdigmR8jIR8k318gId7gHafjIRDfpOLgoCPgYOLOnVrd3GWWYKChWtHiWt5e3prgn5+fXGHYXyLfYJsdXebgIB4fYh5aXVxhGuJcJR8VYSOhXVwjIWLaHV3cIOKcYKWdYdhTV+Dfn6RkH+KdGORenGQgpSHcYd6hYNpd3t3raV7kHkRjmxqXX0/h4J8gWV9f0N2kI5YYnyCZHGIgY2TX4yEdZZ+f392fo1+foSEgYKNjo+AfHtmXoyBgIV5fIFsinaIiWR/inA/fYSUfnWIdbV8c4JunHtveH58WXRJhXFlco6Qf06Egotya35fi45ng4N6joaHZad0gnxuzZN0X2uNfX6TeYtem4VBe4dycUl6gnZld4B+dZBygWireXhva5iDbIF4e4lpf4F9oHOGl4GFZIGJioWFhJNvon98c4WghnB7inl9qnyAf3x/g3CfXXB1gYR5f2+Pi4KIdHlsd4iGSICHgXVvmHOEjnFxTH97g5GBZY19cIOIhIB4cHRzbZB7cWpof4OTgX54YH2RUZWJboV8i316hIeGT4NihXh0g4WRwWMpiIyFgoGEZ45/e3CGgIV/ZUuWG3g=", "h456gnSHnJBvmUKXj4dPdnt7hHN3pXKFs4Z0hax93ZiTc2aAn6prdqiHaYN0gluKinyVeHCohXehiTl2eHmNoap+e4FfdGKJkHWmnmh0dHderW55kr1rjoeRQ57HmZ5Wj76VgmtuiHeUbol8gYZ8l255iH16o5qpfYiOaYmLZH0/fqR4eIR6qm6QfJCDfVKMmnp9bJWqfnm0p6J9jYN8YW9iYpePl4/RnYKsk3eUfIuRqWtmg5OEh4NsgX2Gin2JpYuce3KEeot4YKiqZoyBnomAYW93pYeShX+LZW93cHWNl8BqhI58cHhoYmV2f3J+f39ninZsZYhYeH18jIiWj49ygZ2UrXxsV42Pk4WbebyYjY6Rd5IhprCogH54jmxobo2JjzSHY5GWeYeBV5iCfop3iYugh315c095pZl8hYZQeIJ8eoF1m4B7m5J4fImJj4ObjI9sfl54fXSAgmmYj5WTZqKBdpSDe4h9iKFPaIxxzJh+V3uJfICmoYekl2zKpZR0XHyKfmxwgn9siomEc4N5e5aVgm2zc4F9gZWKdIx8lnF4jbuDgntrkIF3ZWVQY4BzhJ+Kz1uAeH2JfG1oa2KNdd1edZytjYZ6uWJ7sn+QhJGNfm+lmHaBhot3o4dgiZp+nXqJiY6FlJGEf+l8eKSmiGhYh4mVh3Scd5eBhKZ0gkiMe2BegnWTlWyYiXOSp4F8jX+faZWNfYpUk4l3fWxymHy/fmqApH53km+Zd6J/cot9dj9+oY9YbaONa3+CaKSHoXq6fYKLhqGKhIp3aHZRro55kGd7ZIWDeZRqhIp7jJgibo5znXyReoZ0dn6Ab3+Tc32uNG+caoaLVouHlW1nan2WeX5xupdug3t3e3l6m3yWdXSbgoiVpnKXjpyKh3ZejsqRWn5KXHq7h4ZmaVebVICKmX6yfpeFjn9vV4hxcWtSenOGU46Tib5sf3OLjG+Pp4uFZpRxbIiYa7N7goR6mnRqxY53qn9/kHuAjI+SnZCJgGh7hJWGiaKphGtyjaSMbbSlkmZucYh+fXNzlHuWb4OBj32HcIeBvLR6SYxumoOEhFZqsW2GlZCCop+CcLOLfYuQd3PEkHd4YZ90eHaYdpSBja+Dkzl5hX9ud3dxhHKtfZKMd4aznp+Ti4GKcJp8dYRXdYhHkHJ2koaadWuCnnJojZNxhYakV6ktk3yJb4SIl5JmiIaNe2uKiclahpR3cIGmg4pzh4OCSXOHfH57loSNMH94VIt9c7OFjZR2cZJdbKN0fZB0YoODT4LYjImdqo58gXVpuZvCnnuycoWQd7GxaEVtwnOnkHGai3uQd3ulcn5ye22Hn2qIf32VgH6ItoGAnrWHcHl+aINyhYtofIeEYZ+eb36XnX2Uq4WLfoKNmG5/joR9hqp7iH56fWGrjZCDcXOFlmZyfm9ebHabi7uCjsB2hpyIWJWBe3dTJIBhq5l/qnp6fXuJi6BreZJylHuzd49TmX12g6VUv1pomHl2Wreaj1aDeqJ2epyRfaSLcHuRQJWDjHuTd6Mlc42WoYeGpnCHioNzvGSqgFd5n4KdjY9siWJtjaSArHuMqXmfb4KZbWZQdHvBhW2Qe2R/hLSDmj1yfaJ8fZehiIxygY54Y4d5mJOHcIZ9d4qG/4WuWnCgiICHlpOUiJ+EkH94go48gHR3Yougi3dFj5qWJZBve393qHiNlFpzS2g=", "hXmFiYaEf4eHe6OJkJSJcXWVdnp7eFOAtHxcem1xgnSDdph5WYaFc2qBlINwfKd+eHladYC+iYWTlaqdcIJyj4qKj3SdeVN5hGOJeGiHl3WkgX6uolybc4Fue4XBds6BTMBac7t4cHhzknJ7e3+EmoGJhYV0k4OKd3iNhn1zXLKNfoWBjHNfdYW/W26PlImVf2J6cpRzfWuQjGl+mJh8fY54krB6cYZ/kXh8lYSMinZio6OHdmCadnt9gHdmp4J/bzaRe3FyhX6GgoFqf1aOhW2DkG1yW4mJenJHhK14fYSHgLmOiZl0hnx8komKh4iFf3pKcoeLiHuVeY2HboZ/cYBtaIGDkHmKi4GAY3WZeHmUjXp4dHSaapKIgKWJc2Jymk51hbxdgnOVg5h/c4Z6e2R5hXWbfWxZfoSAqrd+k4l1b3+SlYB5hXaHlIRVhq2ReFuMeJJ3eYB0kYlpaIioYXaEnpxzfXZ+e4FzlX+Ica970np7aYF2XmN1oW/Xc4lcgYKCh2BofYWHeJNbbop6fom6fqZdgV57Z3JagIR+dnp7gJNgcHh7go+Ei4xpQGWDmoB0g2B8T2Z7gX54bG+ogmyqe4eagIrJlHaCb35/Z05xem5qY4B6iY14X4OKVYthmZB1c4KNjoh7c2aSa5VieoC+d3eVfJRte3ORe7R7jXqBgaKOfVEBkGp9Y4JqeiR6gH2BdIR4pHiBf3qeb3N6gXdNbWtnh3aEc2CKfJWKeZ2dlHOB5o53zY6ihoOLgIOKgHdblDlvf4h7i6SDhHF+goN8Y2x2eIFiWH15f4eBfZ+YVJGkc5iEj4SJd2NahmWCd3dlioRQhXuCXIiVenRohpdmh4FgfHeCjmzReIB6hHuFo3mXdHJogK5ig2pgf5OAo3udqY9ppnt2f4JzeKeGiqZbnoKIiYiGhVSDdnmAc4d/lnKOhZyKrVlmiEyAfXWLf4SCq4F+eXV+nUaAkHmIg3h/joF1WEp8cH90eIOPdIl2epqDdnBxa36zmXuRhJ+RjJvYjZqMnCuHhLB7cnR3bIheaHx0iIVxg5l6fVh3bpCHYnyDgmaHsERKko2laZ+OeHJcfX2AY4mSd5RzkW+Kintdgn5vgIhncX6Ce4B7gX6agoKWhY2GgnKQmX54e3yWc29qeHNoeKl2Ykp6aX51aomHdTWEiYCDWGurjX6Od46DjINzdWpSboeHTIZ9eY9veniDhm6QfY50aIFYd2Z+jXiFindzhoB8jYB0toSlg4GHdIp9fn9/gTWCgnuPiYHna6F7Woxujaulkn3BJYSBbXd7hWeCfn+aj117T5uGe3t9cYeAeFNpgaR0fn99fml6iXeCfoKRpmx9aYyQknl7hH6RcXV9eHljnHuFZHpxnHmThnNrkXeAjImGlIVkcm+SfU6RaXd0f4V4iYuJdoabfYhwjG9zeI+KQHp1fnpUdnuNvHWedGl8jXp5kXWin3J3hZCBdYJlhH97hJB7h39/f3WTbHl/lYhYg493fpCdhZV+j5BqjXl7bIOAqn6Ti2V7iIN3fHmDbWJMe4OGgqB+f4B6fXaDcH6FdIJ7dIZzbISDfH+yjZOUh3N1hGSbZoBniIV4em2zfYmAgnuDlcfTeYCakYt4aF2KqoB+h0p9fcR9Vm56l6GJjn59fGx9iIt8lXyFh2anim5/mXhqaGV+Y3OZdIlze42NioCKj6CLkk0="];
function makeEmotionFuse(options={}){
  const clip=(v,a=0,b=1)=>v<a?a:v>b?b:v,step=(a,b,v)=>{const t=clip((v-a)/(b-a));return t*t*(3-2*t)},fin=(v,d=0)=>typeof v==='number'&&v-v===0?v:d,mix=(d,tau)=>1-Math.exp(-d/tau),arr=n=>new Float64Array(n);
  const CLASS=['neutral','happy','sad','surprise','fear','disgust','anger','contempt'],NC=8;
  const EMO=['anger','sad','shock','fear','disgust','joy','smug','shy'],K=EMO.length,KEY=Object.fromEntries(EMO.map((k,i)=>[k,i])),TEACH=['anger','sad','shock','fear','disgust','joy','smug','shy'];

  // ── 脸形线索。每个特征做足约等于 1，都相对平静脸
  const F=['bd','bu','bi','sh','wd','tl','sm','fr','op','ro','pk','st','sk','ns','pr','tg','as','gs','gd','hd','pf','wail'],NF=F.length,f=Object.fromEntries(F.map((k,i)=>[k,i]));
  // bd 皱眉 bu 挑眉 bi 眉心上提 sh 合眼 wd 瞪眼 tl 下眼睑收紧 sm 嘴角扬 fr 嘴角撇 op 张口 ro 收圆 pk 噘嘴 st 扯嘴 sk 歪嘴 ns 皱鼻 pr 抿嘴 tg 吐舌 as 左右不对称 gs 眼瞟一边 gd 眼往下 hd 低头 pf 鼓腮
  // 每做足一个动作，给每种情绪加减多少对数几率；bias 是「平时就不太会出现」。取自表情学里各情绪的常见动作组合，不是训练出来的
  const FACE={
    anger:  {bias:-2.3,wail:-4,bd:3.6,fr:1.0,pr:.5,tl:.4,ns:.9,st:.7,op:.4,sm:-2.6,bi:-2.2,bu:-1.6,sh:-1.4,tg:-2,sk:-1.2,gs:-.7,gd:-.3,pf:.3},
    sad:    {bias:-2.3,wail:6.5,bi:3.1,fr:1.7,tl:.4,sh:.5,gd:.4,hd:.4,op:.2,pr:.3,sm:-2.8,bd:-1.2,bu:-1.3,wd:-1.6,tg:-2,ro:-.4},
    shock:  {bias:-2.8,wd:2.5,bu:1.9,op:1.4,ro:.5,sm:-1.4,bd:-2.6,sh:-3,fr:-.4,st:-.3,tg:-2,tl:-.8,bi:-.2},
    fear:   {bias:-2.8,wd:2.1,bi:2.0,st:1.3,bu:.3,op:.3,fr:.4,bd:.2,sm:-2.4,sh:-1.4,tg:-2,gd:-.3},
    disgust:{bias:-2.7,wail:-4,ns:2.6,bd:2.0,fr:1.0,tl:.6,sk:1.3,gs:.8,sh:.3,sm:-2.2,wd:-1.8,bi:-1.4,bu:-.6,op:-1.3,st:-.3,tg:-.5},
    joy:    {bias:-2.2,sm:3.8,tl:.5,op:.3,bd:-2.0,fr:-2.4,bi:-.4,ns:-.4,tg:-.6},
    smug:   {bias:-2.8,sm:1.5,as:2.3,gs:.4,bu:.4,sk:.4,op:-1.8,bd:-.6,wd:-1.5,bi:-1.2,fr:-1.2,tg:-2,tl:-.3},
    shy:    {bias:-2.8,sm:1.5,gd:1.6,gs:.8,bi:1.3,hd:.8,pk:.3,op:-1.6,bd:-2.4,wd:-1.4,fr:-.8,bu:-.3,tg:-2}};
  const WG=arr(K*NF),BIAS=arr(K);EMO.forEach((e,k)=>{for(const n in FACE[e])if(n==='bias')BIAS[k]=FACE[e][n];else WG[k*NF+f[n]]=FACE[e][n]});
  // 明显的反证：这些动作做得很清楚时，别的线索再强也不算
  const VETO=[['anger','sm',.45,.8],['anger','sh',.5,.95],['sad','sm',.4,.75],['fear','sm',.45,.8],['disgust','sm',.55,.9],['shock','sh',.4,.8],['shock','bd',.5,.9],['fear','sh',.6,.95],['joy','fr',.5,.9],['shy','bd',.4,.8],['smug','bd',.6,1]].map(([e,n,a,b])=>[KEY[e],f[n],a,b]);
  const MOUTH=new Uint8Array(NF);for(const k of ['sm','fr','op','ro','pk','st','sk','pr'])MOUTH[f[k]]=1;

  // ── 外观线索。每行是「真是这种情绪时，模型各类平均给多少」，把常见的认混写进去：惊/怕、怒/厌、丧/平静
  const SEEN=[[.74,.04,.08,.03,.02,.02,.04,.03],
    [.14,.01,.07,.03,.09,.16,.46,.04],[.18,.01,.50,.02,.07,.15,.05,.02],[.08,.05,.02,.62,.18,.02,.02,.01],[.08,.01,.12,.30,.42,.03,.03,.01],
    [.12,.02,.07,.01,.03,.52,.18,.05],[.06,.88,.01,.02,.01,.01,.005,.005],[.22,.33,.03,.01,.01,.05,.04,.31],[.30,.47,.09,.02,.03,.02,.01,.06]];
  const LS=arr(K*NC),LT=arr(NC);for(let c=0;c<NC;c++){LT[c]=Math.log(SEEN[0][c]);for(let k=0;k<K;k++)LS[k*NC+c]=Math.log(SEEN[k+1][c]/SEEN[0][c])}
  const VAL=[-1,-1,.1,-.7,-.9,1.1,.5,.45],ARO=[.8,-.5,1.1,.9,.2,.4,-.1,-.2];
  const ORDER=(options.order||CLASS).map(k=>CLASS.indexOf(({happiness:'happy',sadness:'sad',surprised:'surprise',angry:'anger',disgusted:'disgust',fearful:'fear'})[String(k).toLowerCase()]||String(k).toLowerCase()));
  const W={geo:1,emo:1.9,va:.8,audio:1,taught:1.15},UNK=.7,EOFF=.8,EV=10,ES=2.6,TW=.7,AG=.8,TAU=.14,LEAK=1.4,PRIOR=.022;

  const names=options.names?Object.fromEntries(options.names.map((k,i)=>[k,i])):null;
  let A=null;const act=k=>{if(!A)return 0;return clip(fin(names&&typeof A.length==='number'?A[names[k]]:A[k]),-1.3,1.3)},pair=k=>.5*(act(k+'L')+act(k+'R'));
  const BS=['browDownLeft','browDownRight','browInnerUp','browOuterUpLeft','browOuterUpRight','eyeBlinkLeft','eyeBlinkRight','eyeSquintLeft','eyeSquintRight','eyeWideLeft','eyeWideRight','jawOpen','mouthFrownLeft','mouthFrownRight','mouthFunnel','mouthPucker','mouthPressLeft','mouthPressRight','mouthShrugLower','mouthSmileLeft','mouthSmileRight','mouthStretchLeft','mouthStretchRight','noseSneerLeft','noseSneerRight','eyeLookInLeft','eyeLookOutLeft','eyeLookInRight','eyeLookOutRight','eyeLookDownLeft','eyeLookDownRight','eyeLookUpLeft','eyeLookUpRight'],NB=BS.length,b_=Object.fromEntries(BS.map((k,i)=>[k,i]));
  const B=arr(NB),B0=arr(NB),two=(k)=>.5*(B[b_[k+'Left']]-B0[b_[k+'Left']]+B[b_[k+'Right']]-B0[b_[k+'Right']]),one=k=>B[b_[k]]-B0[b_[k]];

  // ── 状态
  // 平静样本的均值和方差，边来边算，不留历史
  const stat=n=>({n:0,sec:0,m:arr(n),s:arr(n)}),feed=(q,v,d)=>{q.n++;q.sec+=d;for(let i=0;i<q.m.length;i++){const e=v[i]-q.m[i];q.m[i]+=e/q.n;q.s[i]+=e*(v[i]-q.m[i])}},wipe=q=>{q.n=q.sec=0;q.m.fill(0);q.s.fill(0)};
  const X=arr(NF),H=arr(NF),G=arr(NF),day=arr(NF),full=arr(NF),own=arr(NF),varG=arr(NF);           // 这一帧、稳住后的、按个人幅度换算后的；平时水平、做足水平、教出来的做足水平
  const lp=arr(NC),P0=arr(NC),sigma=arr(NC),D=arr(NC),Q=arr(NC),q=arr(NC),varD=arr(NC),hpE=arr(NC),va0=arr(2),va=arr(2),vaNow=arr(2);
  const eG=arr(K),eE=arr(K),eA=arr(K),eP=arr(K),tP=arr(K),z=arr(K),plain=arr(K).fill(-3),hold=arr(K),zs=arr(K),post=arr(K+1),auth=arr(K),goal=arr(K),cur=arr(K);
  const warmB=stat(NB),warmE=stat(NC),warmV=stat(2);let warmM=null,m0=null,varM=null,emb=null;
  const FULL0=.70,FLOOR=.40,E_FULL=4.2;
  const stock=()=>TALKING.map(b=>{const s=atob(b),v=new Float32Array(s.length);let z=0;for(let i=0;i<s.length;i++)z+=(v[i]=s.charCodeAt(i)-128)**2;z=Math.sqrt(z);return v.map(x=>x/z)});
  let slow=null,common=stock(),chat=[],chatAt=-1e9,chatN=0,known=0;
  let ready={},now=-1e9,calAt=0,emoAt=-1e9,seenAt=-1e9,sndAt=-1e9,sinceObs=1e9,talk=0,shape=0,shapeMove=0,shapePath=0,shapeNet=0,blinkFor=0,angle0=arr(3),angleN=0,angle=arr(3),turn=0,vaOn=0,poseE=1,calmFor=0,snd={},sobbing=0,raging=0,sobCur=0,rageCur=0,lit=0,busy=null,lesson=null,protos={},scale=[1,1,1];
  function calibrate(){
    ready={face:false,emo:false,va:false,snd:false};wipe(warmB);wipe(warmE);warmE.first=0;wipe(warmV);warmM=null;m0=null;varM=null;emb=null;slow=null;chat=[];chatAt=-1e9;known=0;hold.fill(0);
    X.fill(0);H.fill(0);G.fill(0);day.fill(0);D.fill(0);Q.fill(0);va.fill(0);zs.fill(0);z.fill(0);eG.fill(0);eE.fill(0);eA.fill(0);eP.fill(0);tP.fill(0);auth.fill(0);goal.fill(0);post.fill(PRIOR);post[K]=1-K*PRIOR;
    for(let j=0;j<NF;j++){full[j]=Math.max(own[j],FULL0*(own[j]?0:1));varG[j]=.012}varD.fill(.25);for(let c=0;c<NC;c++)if(!(hpE[c]>0))hpE[c]=E_FULL/1.6;
    calAt=now;emoAt=sndAt=-1e9;talk=shapeMove=shapePath=shapeNet=blinkFor=calmFor=lit=0;angle0.fill(0);angleN=0;busy=null;snd={floor:null,usual:-30,heard:0,db:-90,loud:0,voice:0,bright:0,bright0:0,brightN:0,cry:0,shout:0,laugh:0,cry0:0,shout0:0,laugh0:0,events:false,near:1};
  }
  calibrate();now=-1e9;
  function finishFace(){if(ready.face)return;if(warmB.n>=4)B0.set(warmB.m);ready.face=warmB.n>=4}
  function finishEmo(){
    if(ready.emo||warmE.n<4)return;const n=warmE.n,n0=3;    // 样本少就往一般人的平静脸靠一点
    for(let c=0;c<NC;c++){P0[c]=(n*warmE.m[c]+n0*LT[c])/(n+n0);sigma[c]=clip(Math.sqrt((warmE.s[c]+4*.09)/(n+4)),.18,.8);varD[c]=sigma[c]*sigma[c]+.1}
    if(warmV.n>=4){va0.set(warmV.m);ready.va=true}
    if(warmM&&warmM.n>=4){const v=warmM.s,k=v.length;let a=0;for(let i=0;i<k;i++)a+=v[i]/warmM.n/k;a=Math.max(a,1e-8);m0=Float64Array.from(warmM.m);varM=arr(k);for(let i=0;i<k;i++)varM[i]=(v[i]+8*a)/(warmM.n+8)+.5*a}
    ready.emo=true;
  }
  const finishCalibrate=()=>{finishFace();finishEmo()};

  // ── 一、脸形
  const both=(a,b)=>{a=clip(a,0,1.3);b=clip(b,0,1.3);return a>b?.65*a+.35*b:.65*b+.35*a};     // 两种量法取偏大的那个：live.js 的死区会把很轻的动作吃掉，原始读数还留着
  function readFace(face,d){
    A=face.act||null;const bs=face.bs;if(bs)for(let i=0;i<NB;i++)B[i]=clip(fin(bs[BS[i]],B0[i]));
    const M=face.mat;if(M&&M.length>=11){const s=Math.cbrt(Math.abs(M[0]*(M[5]*M[10]-M[6]*M[9])-M[4]*(M[1]*M[10]-M[2]*M[9])+M[8]*(M[1]*M[6]-M[2]*M[5])))||1,g=57.29578;angle[0]=fin(-g*Math.atan2(M[8]/s,M[10]/s));angle[1]=fin(g*Math.asin(clip(M[9]/s,-1,1)));angle[2]=fin(g*Math.atan2(M[1]/s,M[5]/s))}
    else if(face.head)for(let i=0;i<3;i++)angle[i]=clip(fin(face.head[i]),-90,90);
    const blink=Math.max(B[b_.eyeBlinkLeft],B[b_.eyeBlinkRight]),calm=blink<.45&&B[b_.jawOpen]<.15&&B[b_.mouthSmileLeft]+B[b_.mouthSmileRight]<.8;
    if(!ready.face){if(bs&&(calm||now-calAt>2.5)){feed(warmB,B,d);angleN++;for(let i=0;i<3;i++)angle0[i]+=(angle[i]-angle0[i])/angleN}if(bs?warmB.sec>1.1||now-calAt>4:now-calAt>1.5){if(bs)finishFace();else ready.face=true}if(!ready.face)return}
    turn=Math.max(Math.abs(angle[0]),1.3*Math.abs(angle[1]-angle0[1]));
    // 眨眼：刚合上的四分之一秒里什么都不更新，不然下眼睑、眉毛都会跟着抖
    const lid=Math.min(clip(act('闭眼L')),clip(act('闭眼R'))),shutNow=Math.max(lid,A?0:step(.35,.6,Math.min(one('eyeBlinkLeft'),one('eyeBlinkRight'))));blinkFor=shutNow>.4?blinkFor+d:shutNow<.2?0:blinkFor;const blinking=blinkFor>0&&blinkFor<.26;
    const w=X;w[f.sh]=shutNow;w[f.op]=both(act('大张口'),one('jawOpen')/.5);w[f.ro]=both(act('收圆'),one('mouthFunnel')/.45);w[f.pk]=both(act('噘嘴'),one('mouthPucker')/.6);w[f.tg]=clip(act('吐舌'),0,1.2);w[f.pf]=clip(pair('腮鼓'));
    // 说话：嘴形一直在变。变得越快，嘴部读数越不当表情看
    const s=w[f.op]+.6*w[f.ro]+.6*w[f.pk];{const v=clip((s-shape)/d,-6,6),k=mix(d,.4);shapePath+=k*(Math.abs(v)-shapePath);shapeNet+=k*(v-shapeNet);shapeMove=shapePath-Math.abs(shapeNet);shape=s}  // 走过的路减去净位移：来回变才是说话，一下子张开不是
    talk+=mix(d,.25)*(Math.max(step(.35,1.3,shapeMove),snd.near*snd.voice*step(.12,.6,shapeMove))-talk);
    if(!blinking){
      w[f.bd]=both(pair('眉压'),two('browDown')/.42);w[f.bu]=both(pair('眉挑'),two('browOuterUp')/.55);w[f.bi]=both(pair('眉内扬'),(one('browInnerUp')-.6*Math.max(0,two('browOuterUp')))/.30);
      w[f.wd]=both(pair('瞪眼'),(two('eyeWide')-.08)/.45);w[f.tl]=both(pair('下睑'),two('eyeSquint')/.35);w[f.sm]=both(pair('嘴角扬'),two('mouthSmile')/.6);w[f.fr]=both(pair('嘴角撇'),Math.max(two('mouthFrown')/.35,.7*one('mouthShrugLower')/.5));
      w[f.st]=both(act('扯嘴'),two('mouthStretch')/.4);w[f.sk]=clip(Math.abs(act('歪嘴')),0,1.2);w[f.ns]=both(act('皱鼻'),two('noseSneer')/.3);w[f.pr]=clip(two('mouthPress')/.45,0,1.2);
      w[f.as]=clip(1.6*Math.abs(act('嘴角扬L')-act('嘴角扬R'))+.9*Math.abs(act('眉挑L')-act('眉挑R'))+.4*Math.abs(act('歪嘴'))*step(.1,.3,w[f.sm]),0,1.2)*(1-step(12,28,turn));
      const gx=.5*(one('eyeLookInLeft')-one('eyeLookOutLeft')+one('eyeLookOutRight')-one('eyeLookInRight')),gy=.5*(one('eyeLookDownLeft')+one('eyeLookDownRight')-one('eyeLookUpLeft')-one('eyeLookUpRight'));
      w[f.gs]=clip(Math.abs(gx)/.4,0,1.2);w[f.gd]=clip(gy/.4,0,1.2);w[f.hd]=clip((angle0[1]-angle[1]-4)/14);
    }
    const quiet=post[K]>.6;let most=0;
    for(let j=0;j<NF;j++){
      // 稳住：眼睛合上要保持一会儿才算，说话时嘴形也是；松开立刻算松开
      const up=j===f.sh?.16:MOUTH[j]?.06+.30*talk:.07,v=w[j];if(!(blinking&&j!==f.sh))H[j]+=mix(d,v>H[j]?up:.06)*(v-H[j]);
      const h=H[j];if(MOUTH[j]?j===f.sm||j===f.fr:j!==f.gs&&j!==f.gd&&j!==f.hd)most=Math.max(most,h);
      // 这个人平时就在的水平（约七成分位），最多扣 .3；做足的水平：见到更大的很快跟上，之后慢慢降，不低于 .40 和平时起伏的 2.6 倍，所以噪声不会被放大
      if(!busy){day[j]=clip(day[j]+d*(quiet?.035:.008)*(h>day[j]?.7:-.3),0,.3);if(quiet){const v=Math.min(.2,(h-day[j])*(h-day[j]));varG[j]+=mix(d,v>varG[j]?.5*EV:EV)*(v-varG[j])}}
      const low=Math.max(own[j]?.8*own[j]:FLOOR,day[j]+ES*Math.sqrt(varG[j]));if(!busy)full[j]=clip(full[j]+(h>full[j]?mix(d,.4)*(h-full[j]):mix(d,own[j]?400:55)*(low-full[j])),Math.min(low,1),1);
      const dz=day[j]+.05;G[j]=clip((h-dz)/Math.max(.2,full[j]-dz),0,1.25);
    }
    G[f.sh]=step(.45,.85,H[f.sh]);
    G[f.wail]=Math.max(step(.35,.7,H[f.sh]),.75*step(.12,.35,G[f.st])*(1-step(.35,.6,G[f.op])))*step(.35,.8,G[f.tl])*Math.max(step(.2,.5,G[f.st]),step(.3,.7,G[f.fr]))*(1-step(.2,.5,G[f.sm]))*(1-step(.3,.6,G[f.pk]));
    // 龇牙大喊时识别模型会把咧开的嘴读成笑：鼻子皱着、眉又压着，就把「笑」扣掉
    G[f.sm]*=1-.9*step(.25,.6,H[f.ns])*step(.08,.25,H[f.bd]);
    // 没皱鼻皱眉也可能是吼或嚎哭：嘴又张又咧时，由声音和外观模型来定是笑还是龇牙
    G[f.sm]*=1-.85*step(.3,.6,G[f.st])*step(.2,.45,G[f.op])*Math.max(Math.max(ev[0],ev[4])*(1-step(.25,.6,snd.laugh)),poseE*step(.8,2.2,Math.max(eE[KEY.anger],eE[KEY.sad])-eE[KEY.joy]));
    calmFor=most<.22?calmFor+d:0;
    // 完全放松时跟着光线、坐姿慢慢挪零点
    if(calmFor>1&&post[K]>.8){const k=mix(d,25);for(let i=0;i<NB;i++)B0[i]+=k*(B[i]-B0[i]);for(let i=0;i<3;i++)angle0[i]+=k*(angle[i]-angle0[i])}
    const trust=1-.55*talk;
    for(let k=0;k<K;k++){let s=0;for(let j=0;j<NF;j++){const c=WG[k*NF+j];if(c)s+=c*G[j]*(MOUTH[j]&&j!==f.sm?(c>0?trust:1-.4*talk):1)}if((k===KEY.shock||k===KEY.fear)&&s>0)s*=.3+.7*step(.1,.4,G[f.wd]+gasp());eG[k]=clip(s*(1-.4*step(22,42,turn)),-5,5)}    // 抬着眉毛说话不是吓到，眼睛真的瞪大才算
  }

  // ── 二、外观模型：在对数空间里减掉这个人的「平静偏向」，再按个人幅度放大
  // 眉毛抬起来的同时张着嘴、又不是在说话，也是吓到的样子，不一定非要瞪眼
  const gasp=()=>1.1*Math.min(Math.max(H[f.bu],H[f.bi]),1.6*H[f.op]+.6*H[f.ro]+.5*H[f.st])*(1-.8*talk);
  const startled=()=>ready.face?.12+.88*step(.15,.45,G[f.wd]+gasp()+.35*(1-talk)*Math.max(G[f.bi],.6*G[f.bu])):1;
  function readEmo(e,blinking){
    const p=e.p;if(!p||!(p.length>=2))return false;let s=0;lp.fill(0);for(let i=0;i<ORDER.length&&i<p.length;i++){const c=ORDER[i],v=fin(p[i],-1);if(v<0)return false;if(c>=0){lp[c]+=v;s+=v}}if(!(s>1e-6))return false;
    for(let c=0;c<NC;c++)lp[c]=Math.log(clip(lp[c]/s,0,1)+.008);const gap=clip(now-emoAt,.02,.3);
    const V=e.va,hasV=V&&V.length>=2&&fin(V[0],9)<9&&fin(V[1],9)<9;if(hasV){vaNow[0]=clip(V[0],-1,1);vaNow[1]=clip(V[1],-1,1)}
    let M=e.emb;if(!(M&&M.length>=8&&M.length<=4096)||(m0&&m0.length!==M.length))M=null;else for(let i=0;i<M.length;i++)if(M[i]-M[i]!==0){M=null;break}
    if(blinking)return true;                                    // 眨眼那几帧模型爱说「难过」，跳过，但算它在线
    if(!ready.emo){
      // 模型可能比脸晚很久才载入好，所以自己单独凑平静样本：脸放松时才收；等太久就先用着
      if(!warmE.first)warmE.first=now;const ok=!ready.face||calmFor>.1||now-warmE.first>5;
      if(ok){feed(warmE,lp,gap);if(hasV)feed(warmV,vaNow,gap);if(M){warmM=warmM||stat(M.length);if(warmM.m.length===M.length)feed(warmM,M,gap)}}
      if(warmE.n>=10&&warmE.sec>.9)finishEmo();return true;
    }
    const k=mix(gap,.10);{const h=Math.exp(lp[1]);beam+=mix(gap,.12)*(step(.6,.9,h)-beam)}let c0=0;for(let c=0;c<NC;c++)c0+=SEEN[0][c]*(lp[c]-P0[c]);
    for(let c=0;c<NC;c++)Q[c]+=k*clip(lp[c]-P0[c]-c0-Q[c],-2.2,2.2);       // 每次最多挪一点：单独跳一下的读数压不过来
    if(hasV&&ready.va){va[0]+=k*(vaNow[0]-va0[0]-va[0]);va[1]+=k*(vaNow[1]-va0[1]-va[1]);vaOn=1}
    if(M&&m0){if(!emb)emb=arr(M.length);for(let i=0;i<M.length;i++)emb[i]+=k*(M[i]-m0[i]-emb[i])}
    readBook(gap);let top=0,who=0;const quiet=post[K]>.8;
    for(let c=0;c<NC;c++){const v=Q[c],n=1.1*sigma[c];D[c]=v*v*v/(v*v+n*n);if(c&&D[c]>top){top=D[c];who=c}if(quiet&&!busy)varD[c]+=mix(gap,20)*(Math.min(2,v*v)-varD[c])}
    if(emb&&quiet&&!busy)for(let i=0;i<emb.length;i++)varM[i]+=mix(gap,20)*(Math.min(16*varM[i],emb[i]*emb[i])-varM[i]);
    if(!busy)for(let c=1;c<NC;c++){const lo=Math.min(E_FULL,Math.max(E_FULL/2.4,5*sigma[c])),h=hpE[c];hpE[c]=clip(h+(c===who&&top>h?mix(gap,.6)*(top-h):mix(gap,60)*(lo-h)),lo,E_FULL)}
    let sum=0;for(let c=0;c<NC;c++)sum+=q[c]=Math.exp(clip(LT[c]+D[c]*(c&&D[c]>0?E_FULL/hpE[c]:1.3),-12,12));for(let c=0;c<NC;c++)q[c]/=sum;
    for(let j=0;j<K;j++){let s=0;for(let c=0;c<NC;c++)s+=q[c]*LS[j*NC+c];if(vaOn)s+=W.va/W.emo*clip(1.6*VAL[j]*va[0]+1.2*ARO[j]*va[1],-1.4,1.4);s+=EOFF;if((j===KEY.shock||j===KEY.fear)&&s>0)s*=startled();eE[j]=clip(s,-4,4)}
    // 人放松着、整体也判断是平静时，偏向慢慢跟上
    if(calmFor>1.5&&quiet)for(let c=0;c<NC;c++)P0[c]+=mix(gap,30)*(lp[c]-P0[c]);
    return true;
  }

  // ── 三、声音。响不响和这个人平时说话比；嘴没动却很响，多半是别人在说
  function readAudio(a,d){
    let db=fin(a.db,NaN);if(db!==db){const l=fin(a.level,NaN);db=l===l?20*Math.log10(Math.max(1e-5,l)):NaN}const S=snd;
    if(db===db){
      db=clip(db,-100,0);S.db+=mix(d,.06)*(db-S.db);if(S.floor==null)S.floor=S.db=db;S.floor+=(S.db<S.floor?mix(d,.5):mix(d,25))*(S.db-S.floor);const on=step(7,14,S.db-S.floor);S.voice+=mix(d,.12)*(on-S.voice);
      if(on>.6){S.heard+=d;S.usual+=mix(d,S.heard<3?1:S.db>S.usual?25:12)*(S.db-S.usual)}
      const l=step(5,12,S.db-S.usual)*step(1.5,3,S.heard);S.loud+=mix(d,l>S.loud?.12:.3)*(l-S.loud);
      const br=fin(a.bright,NaN);if(br===br&&on>.6){S.brightN+=d;S.bright0+=mix(d,S.brightN<3?1:20)*(br-S.bright0);S.bright+=mix(d,.2)*(clip((br-S.bright0)/Math.max(.05,.35*Math.abs(S.bright0)),0,1)-S.bright)}else S.bright*=1-mix(d,.3);
    }
    // 事件概率也减掉一直在的底子，背景里放着电视不会一直算
    for(const k of ['cry','shout','laugh']){const v=a[k];if(typeof v!=='number')continue;S.events=true;const x=clip(fin(v)),z0=k+'0';S[z0]+=mix(d,x>S[z0]?40:8)*(x-S[z0]);S[k]+=mix(d,x>S[k]?.16:.3)*(clip((x-S[z0])/(1-Math.min(.6,S[z0])))-S[k])}
    const moved=step(.08,.4,shapeMove)+step(.2,.5,Math.max(H[f.op],.75*G[f.op]));S.near+=mix(d,.3)*((ready.face&&now-seenAt<.6?clip(moved,.3,1):.5)-S.near);sndAt=now;
  }
  function voiceEvidence(){
    const S=snd,fresh=1-step(.4,1,now-sndAt),n=fresh*S.near,c=fresh*(.35+.65*S.near)*step(.25,.7,S.cry),l=fresh*(.35+.65*S.near)*step(.25,.7,S.laugh),h=n*step(.25,.7,S.shout),u=n*S.loud;eA.fill(0);
    eA[KEY.sad]=3*c-1.8*l-.5*h;eA[KEY.joy]=3*l-1.2*c;eA[KEY.anger]=1.9*h+.8*u+.3*n*S.bright*S.loud-1.8*l-.8*c;eA[KEY.shock]=1.0*h+.5*u-.8*c;eA[KEY.fear]=.9*h+.5*c-1.5*l;eA[KEY.disgust]=-.8*l-.8*c;eA[KEY.shy]=-1.2*u-1.5*h;eA[KEY.smug]=-1*u-1.2*h-.6*c;
    return [c,h,l,u,fresh*(.45+.55*S.near)*step(.2,.6,S.shout)];
  }
  let ev=[0,0,0,0,0],beam=0;

  // ── 四之一、教过的脸。外观模型分类前的那层特征有一千多个数，同一个人同一种表情做轻做重，变化的方向差不多，所以只比方向。
  // 说话、转头时也会变，先把这个人平静和说话时常走的几个方向去掉，剩下的才拿来比。每种表情最多记三个样子（闭嘴生气和大喊生气可以各教一次）
  const book={},NEAR=.36,SLOPE=11;
  const dot=(a,b)=>{let s=0;for(let i=0;i<a.length;i++)s+=a[i]*b[i];return s},len=a=>Math.sqrt(dot(a,a)),strip=x=>{const y=Float32Array.from(x);for(const d of common){if(d.length!==y.length)continue;const a=dot(y,d);for(let i=0;i<y.length;i++)y[i]-=a*d[i]}return y};
  function habits(){          // 平静和说话样本里变化最大的六个方向
    const n=chat.length;if(n<12)return;common=n<36?stock():[];const N=chat[0].length,m=new Float32Array(N);for(const x of chat)for(let i=0;i<N;i++)m[i]+=x[i]/n;const X=chat.map(x=>strip(x.map((v,i)=>v-m[i]))),G=X.map(a=>X.map(b=>dot(a,b)));let total=0;for(let i=0;i<n;i++)total+=G[i][i];
    for(let c=0;c<6;c++){let u=Float64Array.from({length:n},(_,i)=>Math.sin(i*2.4+c)+.1),l=0;for(let r=0;r<40;r++){const v=G.map(g=>dot(g,u));l=Math.hypot(...v)||1e-9;u=Float64Array.from(v,x=>x/l)}if(l<.03*total)break;const d=new Float32Array(N);X.forEach((x,i)=>{for(let j=0;j<N;j++)d[j]+=u[i]*x[j]});const z=len(d)||1;for(let j=0;j<N;j++)d[j]/=z;common.push(d);for(let i=0;i<n;i++)for(let j=0;j<n;j++)G[i][j]-=l*u[i]*u[j]}
    for(const k in book)for(const q of book[k]){q.p=strip(q.v);q.n=len(q.p)||1}
  }
  function readBook(gap){
    if(!emb)return;if(!slow||slow.length!==emb.length)slow=Float32Array.from(emb);else{const k=mix(gap,.22);for(let i=0;i<emb.length;i++)slow[i]+=k*(emb[i]-slow[i])}
    // 说话而又没有明显表情的时候，记下几张当作「平时说话的样子」
    let most=-9;for(let k=0;k<K;k++)most=Math.max(most,plain[k]);if(!busy&&now-chatAt>.25&&most<.4&&beam<.3&&(talk>.45||chat.length<10&&most<-1.2)){chatAt=now;chat.push(Float32Array.from(emb));if(chat.length>60)chat.splice(10+Math.floor(chat.length/3)%50,1);if(++chatN%8===0)habits()}
  }
  function matchBook(){          // 每种表情的对数几率；没教过的给 0
    const o={};let first=0;if(!slow||!ready.emo||now-emoAt>1)return known=0,o;const x=strip(slow),n=len(x);let ks=0;
    for(const k in book){let c=-1,a=0;for(const q of book[k]){if(q.v.length!==x.length)continue;const d=dot(x,q.p),v=d/(n*q.n||1);if(v>c){c=v;a=d/(q.n*q.n)}}o[k]=[c,a];ks++}
    const best=Object.values(o).map(v=>v[0]).sort((a,b)=>b-a);
    // 和另一种教过的样子也差不多像，就少信一点
    for(const k in o){const [c,a]=o[k],rival=c===best[0]?best[1]??-1:best[0],sure=step(.07,.20,a);const v=SLOPE*(c-NEAR)-3*step(-.12,.0,rival-c)*(c<best[0]?1:0);o[k]=clip(v>0?v*(.3+.7*step(.02,.18,c-rival)):v,-2.5,4.8)*sure;first=Math.max(first,o[k]/4.8)}
    known=first;return o;
  }
  // ── 四、教过的样子。每种表情记成「从平静脸出发的一个方向」，做到一半也认得；谁都不像时归「不认识」
  // 三块（脸形、外观读数、特征向量）各自除以平时的起伏，再缩到差不多的分量，免得几百维的特征向量一家说了算
  const G2=arr(NF);
  const blocks=()=>[[G2,varG,'g',1,.010],[ready.emo&&now-emoAt<1?D:null,varD,'d',.8,.12],[null,null,'m',1,0]];
  function rescale(){const ks=Object.keys(protos);blocks().forEach(([,v,n],b)=>{let s=0,c=0;for(const k of ks){const p=protos[k][n];if(p&&v&&p.length===v.length){s+=norm(p,v,b);c++}}scale[b]=c?Math.max(.62,s/c/4):1})}
  const FL=[.010,.12,0];function norm(p,v,b){let s=0;for(let i=0;i<p.length;i++)s+=p[i]*p[i]/(v[i]+FL[b]);return Math.sqrt(s)}
  let any=0;
  function readTaught(d){
    eP.fill(0);tP.fill(0);any=0;const bk=matchBook();for(const k in book){any=1;if(k in bk){const j=KEY[k];hold[j]+=mix(d,bk[k]>hold[j]?.30:.08)*(bk[k]-hold[j]);bk[k]=Math.min(bk[k],hold[j]);eP[KEY[k]]=bk[k]*(1-.4*step(20,40,turn))*(bk[k]>0?1-.45*talk:1);tP[KEY[k]]=clip(bk[k]/4.8)}}
    let old=0;for(const k in protos){any=old=1;break}if(!old||!ready.face||now-seenAt>.6)return;
    for(let j=0;j<NF;j++)G2[j]=H[j]-Math.min(day[j],.12);rescale();
    let xx=0,used=0;const T=.55,L=[],bl=blocks();const wide=j=>MOUTH[j]?.10*talk:0;    // 说话时嘴部差多少都不奇怪
    bl.forEach(([x,v,n,w,e],b)=>{if(!x)return;let s=0;for(let i=0;i<x.length;i++)s+=x[i]*x[i]/(v[i]+e+(b?0:wide(i)))-1;xx+=w*Math.max(0,s)/(scale[b]*scale[b])});   // 减 1：每一维平时就会有的起伏不算变化
    for(const name in protos){
      const p=protos[name];let xd=0,dd=0;bl.forEach(([x,v,n,w,e],b)=>{const u=p[n];if(!x||!u||u.length!==x.length)return;let a=0,c=0;for(let i=0;i<x.length;i++){const r=1/(v[i]+e+(b?0:wide(i)));a+=x[i]*u[i]*r;c+=u[i]*u[i]*r}const k=w/(scale[b]*scale[b]);xd+=k*a;dd+=k*c});
      if(!(dd>0))continue;const t=clip(xd/dd,.35,1.15);tP[KEY[name]]=clip(xd/dd,0,1.15);L.push([KEY[name],T*(t*xd-.5*t*t*dd)]);used++;      // 至少按做到三成半算：什么都没做时得负分
    }
    // 「不认识」：变化不小，却没有哪个方向解释得了一半以上，就把分扣掉
    if(!used)return;const un=Math.log1p(Math.exp(Math.min(40,T*.5*xx*UNK-1.2)));for(const [k,l] of L)if(!(EMO[k] in bk))eP[k]=clip((l-un)*(l>un?(1-(1-TW)*talk)*(1-AG*poseE*(1-step(-.6,.8,eE[k]))):1),-2.5,4.5)*(1-.4*step(20,40,turn));
  }
  function teach(name,seconds=2){
    if(name==='rage')name='anger';if(name==='sob')name='sad';if(KEY[name]===undefined)return false;lesson=null;
    busy={name,need:clip(fin(+seconds,2),.8,8),t:0,g:stat(NF),d:stat(NC),m:null,top:0};return true;
  }
  function study(d,newEmo){
    const b=busy;if(!ready.face||now-seenAt>.5)return;b.t+=d;if(b.t<.35*b.need){return}                // 前三分之一还在摆表情，不记
    for(let j=0;j<NF;j++)G2[j]=H[j]-Math.min(day[j],.12);feed(b.g,G2,d);
    if(newEmo&&ready.emo){feed(b.d,D,d);if(emb&&!(now-b.at<.06)){b.at=now;(b.face=b.face||[]).push(Float32Array.from(emb))}}
    if(b.t<b.need)return;busy=null;
    const p={g:Array.from(b.g.m),d:b.d.n>=4?Array.from(b.d.m):null,m:null};
    let v=null,big=9;if(b.face&&b.face.length>=5){v=new Float32Array(emb.length);for(const x of b.face)for(let i=0;i<v.length;i++)v[i]+=x[i]/b.face.length;const q=strip(v);big=len(q);let r=0;for(const x of b.face){const y=strip(x);r+=dot(y,q)/(len(y)*big||1)/b.face.length}if(r<.5)big=0}   // 前后不像同一个表情就不算
    const far=Math.hypot(norm(p.g,varG,0),p.d?.8*norm(p.d,varD,1):0);
    if(b.g.n<5||(v?big<.75:far<1.6)){lesson={name:b.name,ok:false,why:'和平时的样子差得太少，请做夸张一点再试'};return}
    let near=null;if(v){const q=strip(v);for(const k in book)if(k!==b.name)for(const o of book[k])if(dot(q,o.p)/(big*o.n)>.80)near=k}else for(const k in protos)if(k!==b.name){const o=protos[k];let a=0,x=0,y=0;const add=(u,v,s,w)=>{if(u&&v)for(let i=0;i<u.length;i++){const r=w/(s[i]+.02);a+=u[i]*v[i]*r;x+=u[i]*u[i]*r;y+=v[i]*v[i]*r}};add(p.g,o.g,varG,1);add(p.d,o.d,varD,.5);if(a/Math.sqrt(x*y||1)>.94)near=k}
    protos[b.name]=p;if(v){const q=strip(v),L=book[b.name]=book[b.name]||[];L.push({v,p:q,n:big||1});if(L.length>3)L.shift()}lesson={name:b.name,ok:true,why:near?'记住了，但和「'+near+'」很像，两个可能会认混':'记住了'};
    // 教的时候做到多少，就把多少当成这个人的「做足」
    for(let j=0;j<NF;j++)if(WG[KEY[b.name]*NF+j]>.9&&p.g[j]>.14){own[j]=clip(Math.max(own[j],p.g[j]),.26,1);full[j]=own[j]}
    if(p.d){let c=1;for(let i=2;i<NC;i++)if(p.d[i]>p.d[c])c=i;hpE[c]=clip(p.d[c],E_FULL/2.4,E_FULL)}
  }

  // ── 五、合起来，随时间累积
  function observe(o={}){
    const t=fin(o&&o.t,now>-1e8?now+.033:0);let d=t-now;if(!(d>0&&d<.5))d=clip(d>0&&d<1e6?d:.033,.004,.5);now=t;sinceObs=0;if(calAt<-1e8)calAt=now;o=o||{};
    if(o.audio&&typeof o.audio==='object')readAudio(o.audio,d);
    if(o.face&&typeof o.face==='object'){seenAt=now;readFace(o.face,d)}else if(now-seenAt>.25){for(let j=0;j<NF;j++)H[j]*=1-mix(d,.2);G.fill(0);eG.fill(0)}
    let got=false;if(o.emo&&typeof o.emo==='object'){got=readEmo(o.emo,blinkFor>0&&blinkFor<.26);if(got)emoAt=now}
    const seen=now-seenAt<.4&&ready.face?1:0,rE=ready.emo?(1-step(.45,1.3,now-emoAt))*(1-.85*step(16,38,turn)):0;poseE=rE;
    if(busy){study(d,got);post.fill(PRIOR);post[K]=1-K*PRIOR;goal.fill(0);return}
    readTaught(d);ev=voiceEvidence();const extra=now-sndAt<1;
    let sum=0,rate=d/TAU;
    for(let k=0;k<K;k++){
      let v=BIAS[k]+W.geo*seen*eG[k]+W.emo*rE*eE[k]+W.audio*eA[k]+W.taught*eP[k];zs[k]=v;z[k]=v;plain[k]=v-W.taught*eP[k];
    }
    for(const [k,j,a,b] of VETO){const v=seen*step(a,b,G[j])*step(.15,.4,H[j])*(j===f.sm?1-step(.35,.75,G[f.bd])*step(.2,.45,H[f.bd]):1);if(v>0)z[k]=z[k]*(1-v)+Math.min(z[k],-3)*v}
    if(beam*rE>.02)for(const k of [0,1,2,3,4]){const v=beam*rE;z[k]=z[k]*(1-v)+Math.min(z[k],-3)*v}
    // 九个状态（八种情绪＋平静）的前向递推：证据按时间累积，状态之间自然互斥；LEAK 让它始终留一点余地，不会锁死
    let most=0;for(let k=0;k<K;k++){post[k]*=Math.exp(clip(z[k],-6,6)*rate);sum+=post[k]}sum+=post[K];const m=mix(d,1/LEAK);for(let k=0;k<=K;k++)post[k]=(1-m)*post[k]/sum+m*(k<K?PRIOR:1-K*PRIOR);
    for(let k=0;k<K;k++){
      // 只有外观、声音、教过这几路在场才有发言权；全都没有就严格归零
      const s=k===KEY.sad?ev[0]:k===KEY.joy?ev[2]:k===KEY.anger?Math.max(ev[1],.4*ev[3]):k===KEY.shock||k===KEY.fear?.6*ev[1]:0,a=options.geometryAlone?1:1-(1-rE)*(1-(any&&protos[EMO[k]]&&seen?1:0))*(1-.8*(extra?s:0));
      auth[k]+=mix(d,.3)*(a-auth[k]);if(auth[k]<.004)auth[k]=0;
      goal[k]=auth[k]*step(.30,.80,post[k])*(.5+.5*step(.3,4.5,z[k]));if(goal[k]>most)most=goal[k];
    }
    // 大哭＝难过，再加上闭眼、张嘴、哭声里的任意一样；暴怒＝生气，再加上张大嘴或吼
    const open=seen*Math.max(H[f.op],.75*G[f.op])*(1-.6*talk),or=(a,b,c,e)=>1-(1-a)*(1-b)*(1-c)*(1-e),k=mix(d,.2);
    sobbing+=k*(step(.35,.75,or(.75*seen*Math.max(G[f.sh],step(.35,.8,G[f.tl])*step(.18,.55,H[f.sh]+H[f.tl])),.7*step(.15,.45,open),.95*ev[0],.3*ev[3]))-sobbing);
    raging+=k*(step(.35,.75,or(.85*step(.22,.5,open),.55*seen*step(.4,.8,G[f.st])*step(.1,.3,open),.95*ev[4],.7*ev[3]))-raging);
    if(!seen&&now-seenAt>1.5&&!(rE>.1)&&!(ev[0]+ev[1]+ev[2]>.1))goal.fill(0);
  }

  let grin=1;const out={grin:1,agree:{anger:1,sad:1,shock:1},anger:0,rage:0,sad:0,sob:0,shock:0,fear:0,disgust:0,joy:0,smug:0,shy:0,confidence:0,top:'',why:{geo:0,emo:0,audio:0,taught:0}};
  function read(dt=1/60){
    dt=clip(fin(dt),0,.25);sinceObs+=dt;const live=sinceObs<.8;let best=-1,b=.02;
    for(let k=0;k<K;k++){const g=live?goal[k]:0;cur[k]+=mix(dt,g>cur[k]?.07:.18)*(g-cur[k]);if(cur[k]<.002&&g===0)cur[k]=0;out[EMO[k]]=cur[k];if(cur[k]>b){b=cur[k];best=k}}
    sobCur+=mix(dt,.1)*(sobbing-sobCur);rageCur+=mix(dt,.1)*(raging-rageCur);out.rage=out.anger*rageCur;out.sob=out.sad*sobCur;
    out.top=best<0?'':EMO[best];out.confidence=best<0?0:clip(post[best])*auth[best];
    // 面部规则自己亮符号之前，先问这里同不同意：几路线索合起来完全不像这种情绪，就不亮
    {const a=out.agree,y=i=>ready.face?step(-2.2,-1,z[i]):1;a.anger=y(KEY.anger);a.sad=y(KEY.sad);a.shock=Math.max(y(KEY.shock),y(KEY.fear))}
    // 嘴往两边咧开不一定是笑：外观那路不觉得在笑、又更像别的情绪时，grin 变小，嘴角就不往上画
    {const m=(...a)=>Math.max(...a.map(i=>eE[KEY[i]])),g=1-.9*poseE*(ready.emo?1:0)*step(.1,.9,m('anger','fear','sad','disgust')-Math.max(0,m('joy','smug','shy')))*(1-step(.25,.55,Math.exp(lp[1])));grin+=mix(dt,.12)*(g-grin);out.grin=grin}
    const w=out.why,k=best<0?0:best,on=best<0?0:1/4;w.geo=on*clip(eG[k]+BIAS[k],-4,4);w.emo=on*clip(W.emo*poseE*eE[k],-4,4);w.audio=on*clip(eA[k],-4,4);w.taught=on*clip(W.taught*eP[k],-4,4);
    return out;
  }

  // ── 六、把轻的表情推清楚一点。只推同一种表情本来就有的动作；对方明显在做相反动作时让开
  const CLEAR={anger:{'眉压':1.05,'嘴角撇':.6,'皱鼻':.4,'下睑':.35},sad:{'眉内扬':1,'嘴角撇':.75,'下睑':.35},shock:{'眉挑':1.05,'瞪眼':1.05},fear:{'眉内扬':.8,'瞪眼':.85,'眉挑':.4},disgust:{'皱鼻':.95,'眉压':.7,'下睑':.45,'嘴角撇':.6},joy:{'嘴角扬':.9,'下睑':.3},smug:{'嘴角扬':.55},shy:{'眉内扬':.55,'嘴角扬':.45}};
  const EASE={anger:['嘴角扬','眉挑','眉内扬'],sad:['嘴角扬','眉压'],shock:['眉压','下睑'],fear:['嘴角扬','眉压'],disgust:['嘴角扬','眉内扬'],joy:['嘴角撇','眉压'],smug:['嘴角撇'],shy:['眉压','嘴角撇']};
  const ANTI={'眉压':['眉挑','眉内扬'],'眉挑':['眉压'],'眉内扬':['眉压'],'嘴角撇':['嘴角扬'],'嘴角扬':['嘴角撇'],'瞪眼':['闭眼','下睑'],'下睑':['瞪眼'],'皱鼻':[]};
  const PUSH=[],offs={};EMO.forEach((e,k)=>{const sides=n=>n==='皱鼻'?['']:['L','R'];for(const n in CLEAR[e])for(const s of sides(n)){offs[n+s]=0;PUSH.push([k,n+s,CLEAR[e][n],ANTI[n].map(a=>a+s),n.startsWith('嘴角'),n+(s==='L'?'R':s==='R'?'L':'')])}for(const n of EASE[e])for(const s of ['L','R']){offs[n+s]=0;PUSH.push([k,n+s,0,null,n.startsWith('嘴角'),''])}});
  function assist(actions){
    for(const k in offs)offs[k]=0;if(!actions)return offs;const keep=A;A=actions;
    for(const [k,n,to,anti,mouth,twin] of PUSH){
      const I=cur[k];if(I<.02)continue;const a=clip(act(n),0,1.25),s=mouth?1-.6*talk:1;
      if(anti){let against=0;for(const o of anti)against=Math.max(against,act(o));const b=clip(act(twin),0,1.25),side=.5+.5*clip((a+.08)/(Math.max(a,b)+.08));offs[n]+=.55*I*s*side*Math.max(0,to*(.55+.45*I)-a)*(1-step(.18,.45,against))}      // 原来偏一边的，推完还是偏那一边
      else offs[n]-=.6*I*s*a*(1-step(.3,.6,a));                  // 顺手把一点点相反的动作压下去；做得很清楚的相反动作不动
    }
    for(const k in offs)offs[k]=clip(offs[k],-.25,.42);A=keep;return offs;
  }

  const round=a=>a?a.map(v=>+v.toPrecision(5)):null;
  // 一千多个数压成 8 位，存得小一点
  const pack=v=>{let m=1e-9;for(const x of v)m=Math.max(m,Math.abs(x));let s='';for(const x of v)s+=String.fromCharCode(Math.round(x/m*127)+128);return [+m.toPrecision(5),btoa(s)]},unpack=q=>{if(!Array.isArray(q)||!(q[0]>0)||typeof q[1]!=='string')return null;let s;try{s=atob(q[1])}catch(e){return null}if(s.length<8||s.length>4096)return null;const v=new Float32Array(s.length);for(let i=0;i<s.length;i++)v[i]=(s.charCodeAt(i)-128)/127*q[0];return v};
  function save(){const p={};for(const k in protos)p[k]={g:round(protos[k].g),d:round(protos[k].d),m:round(protos[k].m)};return JSON.stringify({kind:'emotion-fuse',v:1,features:F.join(),own:round(Array.from(own)),emo:round(Array.from(hpE)),protos:p,face:Object.fromEntries(Object.entries(book).map(([k,L])=>[k,L.map(q=>pack(q.v))])),common:common.map(pack)})}
  function load(json){
    let j;try{j=typeof json==='string'?JSON.parse(json):json}catch(e){return false}if(!j||j.kind!=='emotion-fuse'||j.v!==1||j.features!==F.join()||!j.protos)return false;
    const good=(a,n)=>Array.isArray(a)&&(n?a.length===n:a.length>=8&&a.length<=4096)&&a.every(v=>fin(v,NaN)===v),p={};
    for(const k of TEACH){const q=j.protos[k];if(q&&good(q.g,NF))p[k]={g:q.g.slice(),d:good(q.d,NC)?q.d.slice():null,m:good(q.m)?q.m.slice():null}}
    common=(Array.isArray(j.common)?j.common:[]).map(unpack).filter(Boolean).slice(0,6);for(const k in book)delete book[k];for(const k of TEACH){const L=((j.face||{})[k]||[]).map(unpack).filter(Boolean).slice(-3);if(L.length&&p[k])book[k]=L.map(v=>{const q=strip(v);return {v,p:q,n:len(q)||1}})}
    protos=p;own.fill(0);if(good(j.own,NF))j.own.forEach((v,i)=>{own[i]=v>0?clip(v,.26,1):0;if(own[i])full[i]=own[i]});if(good(j.emo,NC))for(let c=0;c<NC;c++)hpE[c]=clip(j.emo[c],E_FULL/2.4,E_FULL);return true;
  }
  function forget(name){if(name===undefined){protos={};own.fill(0);for(const k in book)delete book[k]}else{delete protos[name];delete book[name]}for(let j=0;j<NF;j++){let m=0;for(const k in protos)if(WG[KEY[k]*NF+j]>.9&&protos[k].g[j]>.14)m=Math.max(m,protos[k].g[j]);own[j]=m?clip(m,.26,1):0}}
  // 换了坐姿、脸长时间停在一个新的样子上：把它慢慢当成平常脸
  function settle(k){
    if(!ready.face)return;for(let i=0;i<NB;i++)B0[i]+=k*(B[i]-B0[i]);for(let i=0;i<3;i++)angle0[i]+=k*(angle[i]-angle0[i]);
    if(ready.emo&&now-emoAt<1){for(let c=0;c<NC;c++){P0[c]+=k*(lp[c]-P0[c]);Q[c]*=1-k}if(ready.va)for(let i=0;i<2;i++)va0[i]+=k*(vaNow[i]-va0[i]);if(emb&&m0)for(let i=0;i<emb.length;i++){m0[i]+=k*emb[i];emb[i]*=1-k}}
  }
  // 声音听出来的哭和喊也算一处证据
  const heard=k=>k==='tear'?step(.3,.7,ev[0]):k==='vein'?step(.3,.7,Math.max(ev[1],ev[4])):0;
  return {observe,read,settle,heard,get talk(){return talk},assist,calibrate,finishCalibrate,teach,forget,save,load,taught:()=>Object.fromEntries(TEACH.filter(k=>protos[k]).map(k=>[k,book[k]?book[k].length:1])),untaught:()=>TEACH.filter(k=>!protos[k]),EMOTIONS:TEACH.slice(),CLASS,
    get ready(){return {...ready}},get lesson(){return lesson},get teaching(){return busy&&{name:busy.name,progress:Math.min(1,busy.t/busy.need)}},
    get debug(){const m=a=>Object.fromEntries(EMO.map((k,i)=>[k,+a[i].toFixed(2)]));return {talk,turn,trustEmo:poseE,z:m(z),geo:m(eG),emo:m(eE),audio:m(eA),taught:m(eP),near:m(tP),belief:m(post),features:Object.fromEntries(F.map((k,i)=>[k,+G[i].toFixed(2)])),gain:Array.from(hpE,h=>+(E_FULL/h).toFixed(2)).slice(1)}}};
}
if(typeof module!=='undefined')module.exports={makeEmotionFuse};
