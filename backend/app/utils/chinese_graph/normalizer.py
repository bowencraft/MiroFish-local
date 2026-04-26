"""Chinese entity normalization and coarse categorization."""

from __future__ import annotations

import re


class ChineseEntityNormalizer:
    """Normalize candidate entity names and filter obvious Chinese noise."""

    COMMON_SURNAMES = {
        "赵", "钱", "孙", "李", "周", "吴", "郑", "王", "冯", "陈", "褚", "卫", "蒋", "沈", "韩", "杨",
        "朱", "秦", "许", "何", "吕", "施", "张", "孔", "曹", "严", "华", "金", "魏", "陶", "姜", "戚",
        "谢", "邹", "柏", "窦", "章", "云", "苏", "潘", "葛", "范", "彭", "郎", "鲁", "韦", "昌", "马",
        "苗", "方", "俞", "任", "袁", "柳", "鲍", "史", "唐", "费", "薛", "雷", "贺", "倪", "汤", "滕",
        "殷", "罗", "毕", "郝", "邬", "安", "常", "乐", "于", "时", "傅", "皮", "卞", "齐", "康", "伍",
        "余", "顾", "孟", "黄", "萧", "尹", "姚", "邵", "湛", "汪", "祁", "毛", "狄", "明", "计", "伏",
        "成", "戴", "谈", "宋", "茅", "庞", "熊", "纪", "舒", "屈", "项", "祝", "董", "梁", "杜", "阮",
        "蓝", "闵", "席", "季", "麻", "强", "贾", "路", "危", "江", "童", "颜", "郭", "梅", "盛", "林",
        "钟", "徐", "邱", "高", "夏", "蔡", "田", "樊", "胡", "凌", "霍", "虞", "万", "柯", "管", "卢",
        "莫", "房", "裘", "缪", "解", "应", "宗", "丁", "宣", "邓", "单", "杭", "洪", "包", "诸", "左",
        "石", "崔", "吉", "龚", "程", "邢", "裴", "陆", "荣", "翁", "荀", "惠", "甄", "家", "封", "储",
        "靳", "井", "段", "富", "巫", "乌", "焦", "牧", "山", "谷", "车", "侯", "全", "秋", "伊", "宫",
        "宁", "仇", "栾", "武", "符", "刘", "景", "龙", "叶", "简", "饶", "曾", "关", "查", "游", "竺",
        "权", "盖", "公", "欧阳", "司马", "上官", "夏侯", "诸葛", "闻人", "东方", "赫连", "皇甫", "尉迟", "公孙",
    }
    ORGANIZATION_SUFFIXES = (
        "公司",
        "集团",
        "大学",
        "学院",
        "医院",
        "委员会",
        "政府",
        "平台",
        "媒体",
        "银行",
        "科技",
        "资本",
        "出版社",
        "报社",
        "电视台",
        "研究院",
        "研究所",
        "中心",
        "协会",
        "社区",
        "军队",
        "教会",
        "学校",
        "机构",
        "团队",
        "公会",
        "村",
        "城",
    )
    COLLECTIVE_SUFFIXES = (
        "派",
        "教",
        "党",
        "军",
        "团",
        "盟",
        "会",
        "社",
        "公会",
        "学派",
        "部落",
    )
    PERSON_TITLES = (
        "子爵",
        "伯爵",
        "侯爵",
        "医生",
        "教授",
        "记者",
        "皇帝",
        "首领",
        "奶妈",
        "学者",
        "专家",
        "官员",
        "领主",
        "将军",
        "作家",
        "导演",
        "牧师",
        "院长",
        "会长",
        "老师",
    )
    LOCATION_SUFFIXES = ("市", "省", "县", "区", "州", "国", "镇", "村", "岛", "城")
    MAJOR_LOCATIONS = {
        "北京",
        "上海",
        "广州",
        "深圳",
        "杭州",
        "南京",
        "苏州",
        "成都",
        "重庆",
        "天津",
        "武汉",
        "西安",
        "香港",
        "澳门",
        "台湾",
        "中国",
        "美国",
        "日本",
        "英国",
        "法国",
        "德国",
        "意大利",
        "波希米亚",
        "泰拉尔巴",
        "普拉托丰戈",
    }
    ABSTRACT_SUFFIXES = (
        "项目",
        "计划",
        "问题",
        "剧情",
        "文本",
        "报告",
        "观点",
        "事件",
        "内容",
        "工作",
        "情况",
        "结果",
        "故事",
    )
    DISEASE_TERMS = {
        "麻风",
        "麻风病",
        "霍乱",
        "瘟疫",
        "疾病",
        "病症",
        "病痛",
        "传染病",
    }
    ROLE_TOKENS = {
        "产品经理",
        "普通人",
        "网友",
        "用户",
        "作者",
        "人物",
        "组织",
        "公司",
        "机构",
        "平台",
        "民众",
        "信徒",
        "病人",
        "士兵",
    }
    STOPWORDS = {
        "我们",
        "你们",
        "他们",
        "她们",
        "自己",
        "其中",
        "这个",
        "那个",
        "这些",
        "那些",
        "一种",
        "一些",
        "此次",
        "相关",
        "同时",
        "之后",
        "然后",
        "以及",
        "并且",
        "如果",
        "因此",
        "但是",
        "所谓",
        "然而",
        "通过",
        "根据",
        "有时候",
        "并由",
        "以及由",
        "两个极端",
    }
    META_TERMS = (
        "维度",
        "内容细节",
        "核心事件",
        "动作分析",
        "原文引述",
        "深度解构",
        "叙事脚本",
        "二元人性",
        "深度主题",
        "结论",
        "主题",
        "章节",
        "序言",
        "时代背景",
        "哲学",
        "文本",
        "故事",
        "分析",
        "讨论",
        "观点",
        "评价",
        "内容",
        "来源",
        "指南",
        "人物档案",
        "时间地点",
        "原文",
        "动作",
        "核心",
        "结尾",
        "深度",
        "本章",
        "本作",
        "本报告",
        "小说",
        "作品",
    )
    LEADING_NOISE = re.compile(
        r"^(?:在|于|由|向|对|与|和|把|将|为|就|从|被|其|该|这位|那位|一名|一个|一位|某位|某个|某家)+"
    )
    TIME_PREFIX = re.compile(r"^(?:\d{2,4}年(?:\d{1,2}月)?(?:\d{1,2}日)?|近日|今天|昨日|今年|去年)+")
    NON_ENTITY_CHARS = re.compile(r"[，。！？!?；;：:“”\"'‘’（）()《》【】\[\]{}<>]")
    PLAIN_PERSON = re.compile(r"^[\u4e00-\u9fff·]{2,4}$")
    TITLED_PERSON = re.compile(
        r"^[\u4e00-\u9fff·]{2,12}(?:子爵|伯爵|侯爵|医生|教授|记者|皇帝|首领|奶妈|学者|专家|官员|领主|将军|作家|导演|牧师|院长|会长|老师)$"
    )
    FOREIGN_PERSON = re.compile(r"^[\u4e00-\u9fff]{2,8}·[\u4e00-\u9fff]{2,8}$")

    def normalize(self, text: str) -> str:
        value = (text or "").strip()
        value = self.NON_ENTITY_CHARS.sub("", value)
        value = self.TIME_PREFIX.sub("", value)
        value = self.LEADING_NOISE.sub("", value)
        value = re.sub(r"\s+", "", value)
        return value.strip("的了着呢吧吗呀在于和与及并")

    def infer_category(self, text: str) -> str:
        value = self.normalize(text)
        if not value:
            return "unknown"
        if self.looks_like_organization(value):
            return "organization"
        if self.looks_like_location(value):
            return "location"
        if self.looks_like_person(value):
            return "person"
        return "unknown"

    def looks_like_person(self, text: str) -> bool:
        value = self.normalize(text)
        if not value:
            return False
        if value in self.DISEASE_TERMS or any(term in value for term in self.DISEASE_TERMS):
            return False
        if self.looks_like_organization(value) or self.looks_like_location(value):
            return False
        if any(value.endswith(title) for title in self.PERSON_TITLES):
            return True
        if self.FOREIGN_PERSON.match(value):
            return True
        if not self.PLAIN_PERSON.match(value):
            return False
        return self._looks_like_named_person(value)

    def looks_like_organization(self, text: str) -> bool:
        value = self.normalize(text)
        return bool(value) and any(
            value.endswith(suffix)
            for suffix in (*self.ORGANIZATION_SUFFIXES, *self.COLLECTIVE_SUFFIXES)
        )

    def looks_like_location(self, text: str) -> bool:
        value = self.normalize(text)
        if not value:
            return False
        return value in self.MAJOR_LOCATIONS or any(
            value.endswith(suffix) for suffix in self.LOCATION_SUFFIXES
        )

    def is_valid(self, text: str, category: str) -> bool:
        value = self.normalize(text)
        if len(value) < 2:
            return False
        if value in self.DISEASE_TERMS:
            return False
        if "的" in value and len(value) > 4:
            return False
        if value in self.STOPWORDS or value in self.ROLE_TOKENS:
            return False
        if any(term in value for term in self.META_TERMS):
            return False
        if any(value.endswith(suffix) for suffix in self.ABSTRACT_SUFFIXES):
            return False
        if value.isdigit():
            return False
        if category == "person" and len(value) > 10:
            return False
        if category == "organization" and len(value) > 24:
            return False
        if re.search(r"^[一二三四五六七八九十百千万\d]+[年月日章节部篇项条]?$", value):
            return False
        if re.search(r"(创办|加入|担任|推进|表示|认为|指出|负责|合作|监管|报道|支持|反对|回应)", value):
            return False
        if re.search(
            r"(善良|恶行|真理|秩序|社会|技术|冲突|痛苦|背景|寓言|叙事|人性|道德|哲学|权力|智慧|生命|完整|残缺|平衡|现实)",
            value,
        ):
            return False
        if category == "person":
            return self.looks_like_person(value)
        if category == "organization":
            return self.looks_like_organization(value)
        if category == "location":
            return self.looks_like_location(value)
        return False

    def _looks_like_named_person(self, value: str) -> bool:
        if len(value) == 2:
            return value[0] in self.COMMON_SURNAMES
        if len(value) in {3, 4} and value[0] in self.COMMON_SURNAMES:
            return True
        return False

    def strip_person_title(self, text: str) -> str:
        value = self.normalize(text)
        for title in self.PERSON_TITLES:
            if value.endswith(title) and len(value) > len(title) + 1:
                return value[: -len(title)]
        return value
