"""English names for the workflow poster.

Keys are the Chinese names in the layer tables; "Left" and "Right" are as
seen by the viewer (画面左 / 画面右).
"""

GROUPS = ["Hair & headdress", "Face & features", "Sleeves & costume", "Neck & back hair"]

SUBS = {
    "头饰与飘带": "Headdress & ribbons",
    "刘海与短发": "Bangs & bob",
    "垂胸长发": "Long front hair",
    "耳后发束": "Behind-ear locks",
    "后层红带尾": "Back ribbon tails",
    "闭眼": "Closed eyes",
    "睁眼": "Open eyes",
    "眉与鼻": "Brows & nose",
    "闭口": "Closed mouth",
    "张口": "Open mouth",
    "脸底、耳与腮红": "Face base, ears & blush",
    "领结与挂坠": "Collar bow & pendant",
    "胸前白结": "White chest bow",
    "胸衣与束腰": "Bodice & corset",
    "肩袖、腰绳与裙摆": "Sleeves, cords & skirt",
    "颈肩": "Neck & shoulders",
    "后发底与内侧发束": "Back-hair base & inner locks",
}

FLOW = {
    "L4": "Headdress", "L3": "Hair", "L2": "Face & neck", "L1": "Body & costume", "BG": "Background",
    "2F": "Features", "2B": "Blank face & neck", "2FF": "Eyes", "2FB": "Other features",
    "3F": "Main hair", "3B": "Ribbons & wisps", "2FBF": "Brows, nose & mouth", "2FBB": "Blush",
    "3FF": "Bangs & bob", "3FB": "Long hair", "2BF": "Face base with ears", "2BB": "Neck & shoulders",
    "4F": "White-gold headdress & black bows", "4B": "Headdress ribbons",
}

EYES = ["Lash lines", "Highlights", "Iris & pupil", "Eye whites"]

SIDE = {"画面左": "Left", "画面右": "Right"}

# Names after the side prefix has been taken off.
NAMES = {
    # refined layers
    "蕾丝头饰与黑蝴蝶结": "Lace headdress & black bows",
    "头饰红带": "Headdress ribbon",
    "刘海与两侧短发": "Bangs & side bob",
    "长发": "Long hair",
    "后层红带与侧边碎发": "Back ribbon & side wisps",
    "上眼线与睫毛": "Upper lash line",
    "下眼线": "Lower lash line",
    "眼部高光": "Eye highlights",
    "虹膜与瞳孔": "Iris & pupil",
    "眼白": "Eye white",
    "眉": "Brow",
    "鼻尖": "Nose tip",
    "闭口线": "Closed-mouth line",
    "腮红": "Blush",
    "脸底与双耳（含下巴边线）": "Face base & ears (with jaw line)",
    "服装与身体（下颌残线修复）": "Costume & body (stray jaw line removed)",
    "颈部与肩部（下颌补画）": "Neck & shoulders (NB3 jaw fill)",
    "米白背景": "Off-white background",
    # parts
    "头饰上翼褶瓣": "Headdress upper pleat",
    "头饰中段褶瓣": "Headdress middle pleat",
    "头饰下段褶瓣": "Headdress lower pleat",
    "头饰末端小瓣": "Headdress end petal",
    "黑色蝴蝶结": "Black bow",
    "头饰 · 中央菱纹冠瓣": "Headdress · centre diamond crest",
    "头饰红带主带与前端": "Ribbon band & tip",
    "刘海 · 中央圆弧主束": "Bangs · centre arc lock",
    "刘海 · 中央右侧尖束": "Bangs · centre-right point",
    "斜分刘海": "Side-swept bangs",
    "贴颊内弯发束": "Cheek-hugging curl",
    "短发翻翘中束": "Flipped bob lock",
    "鬓侧外弧细束": "Temple outer strand",
    "后颈短卷": "Nape curl",
    "短发 · 头顶分缝与发根": "Bob · crown parting & roots",
    "外绕长卷与发尾": "Outer wrap curl & tip",
    "垂胸长卷主束": "Chest-length main curl",
    "耳后外翻钩卷": "Behind-ear hook curl",
    "耳后内侧碎发": "Behind-ear inner wisps",
    "红带外侧分叉尾": "Forked ribbon tail",
    "闭眼睫线": "Closed-eye lash line",
    "闭合眼皮褶影": "Closed-lid crease shadow",
    "主高光（上方）": "Main highlight (upper)",
    "副高光（下方反光）": "Second highlight (lower)",
    "瞳孔": "Pupil",
    "虹膜（瞳后补色）": "Iris (fill behind pupil)",
    "开口 · 上唇缘": "Open mouth · upper lip",
    "开口 · 下唇缘": "Open mouth · lower lip",
    "开口 · 上齿": "Open mouth · upper teeth",
    "开口 · 舌面": "Open mouth · tongue",
    "开口 · 口腔底（齿舌后补色）": "Open mouth · cavity (fill behind teeth)",
    "下颌与下巴轮廓": "Jaw & chin contour",
    "脸底（耳缘、颌下交叠）": "Face base (ear rims, under-jaw overlap)",
    "耳廓与耳根": "Ear & ear root",
    "颈结 · 中央金扣": "Collar bow · centre gold clasp",
    "颈饰 · 石榴红吊坠与镂空金托": "Necklace · garnet pendant & gold filigree",
    "颈结结翼": "Collar bow wing",
    "颈结后褶与长垂带": "Collar back fold & long tail",
    "白胸结前翼": "White chest bow · front wing",
    "白胸结 · 中央垂片": "White chest bow · centre drop",
    "白胸结后翼": "White chest bow · back wing",
    "腰扣 · 红宝石与菱形金座": "Waist clasp · ruby & gold diamond mount",
    "腰身 · 黑金束腰": "Waist · black-gold corset",
    "胸衣 · 白色胸片与双侧金嵌边": "Bodice · white panel & gold trims",
    "宽袖金边白袖口": "Gold-trimmed white cuff",
    "腰侧绞绳": "Twisted waist cord",
    "上袖荷叶褶与翻领": "Upper-sleeve ruffle & lapel",
    "红色侧裙与深色内折": "Red side skirt & dark inner fold",
    "白裙 · 中央叠瓣": "White skirt · centre petals",
    "白裙侧叠瓣": "White skirt side petals",
    "黑色宽袖身": "Black wide sleeve",
    "裸肩与上臂": "Bare shoulder & upper arm",
    "胸口与衣领内肤色": "Chest & inner-collar skin",
    "白裙 · 前围片与腰后衬": "White skirt · apron & back lining",
    "后发内侧卷束": "Inner back-hair curl",
    "后脑 · 连续内发底": "Back of head · continuous hair base",
}


def name(zh):
    """English name for a Chinese layer or part name; fails loudly if missing."""
    side = ""
    for k, v in SIDE.items():
        if zh.startswith(k + " · "):
            side, zh = v + " · ", zh[len(k) + 3:]
    if zh not in NAMES:
        raise KeyError(f"no English name for {zh!r}")
    return side + NAMES[zh]
