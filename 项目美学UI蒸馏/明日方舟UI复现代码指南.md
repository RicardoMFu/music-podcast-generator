# **明日方舟UI与美学风格Web端复现：从底层架构到代码实现的深度指南**

作为一款在视觉设计领域具有标杆意义的产品，《明日方舟》的UI设计不仅服务于基础的交互功能，更深度参与了游戏世界观的叙事构建。从早期基于极简点阵与几何图形构建的“罗德岛”核心视觉，到后续版本中融入各阵营独特文化属性的体系化设计，再到《明日方舟：终末地》中全面走向3D空间化与写实化渲染的叙事内界面（Diegetic Interface），其设计语言呈现出高度的连贯性与演进深度1。这种被称为“舟味”的美学特征，核心在于对工业现代风、废土科技感以及克制的情感表达的精准把控1。  
在Web前端环境中复现这种高度风格化的UI系统，绝非简单的颜色替换或贴图应用，而是需要从底层架构出发，利用现代CSS（如clip-path、自定义属性、CSS 3D变换等）进行像素级的解构与重组。本报告将全面剖析《明日方舟》及其衍生作品的UI美学内核，针对用户提供的常规Web界面截图进行风格化重构分析，并最终提炼出一份可供直接驱动AI或前端工程团队的代码级底层设计Prompt指南。

## **视觉基石：色彩空间、排版架构与叙事性主题**

《明日方舟》的视觉系统建立在一种极度克制的基础色调之上，通过高饱和度的点缀色来引导用户的视觉焦点与交互预期。这种设计逻辑与现代工业设备的控制面板高度一致，强调信息获取的绝对效率1。

### **模块化的主题色彩系统**

在游戏的演进过程中，制作组为不同阵营和活动引入了专属的色彩体系。例如，莱塔尼亚地区采用黑金配色以彰显古典与威严，而夏季活动（如多索雷斯假日）则会采用高饱和的明亮色彩涂鸦来传递狂欢氛围1。在Web架构中，这种多样性必须通过CSS自定义属性（Design Tokens）来实现全局的主题切换机制2。

| 设计通证 (Token) | 推荐变量名 | 典型色值参考 | 语义与应用场景 |
| :---- | :---- | :---- | :---- |
| **深邃基底色** | \--ak-surface-base | \#121212 | 模拟终端屏幕的底层物理面板，作为一切UI组件的承载层。 |
| **层级悬浮色** | \--ak-surface-elevated | \#1E1E1E 或 \#2A2A2A | 用于弹窗、卡片背景，通过与基底色的微小对比建立Z轴层级。 |
| **罗德岛主视觉** | \--ak-brand-primary | \#016D8D | 标志性的罗德岛蓝，用于核心加载动画、主线导航激活状态4。 |
| **工业警示黄** | \--ak-brand-warning | \#FFC53D | 用于终末地工业设施风格、关键行动确认、警示条纹1。 |
| **高危破坏红** | \--ak-brand-danger | \#FF4545 | 敌方信息指示、破坏性操作按钮、危机合约等极端高压环境主题。 |
| **信息正文色** | \--ak-text-main | \#F9F9FF | 确保在暗色背景下的最高可读性，并非纯白以降低视觉疲劳5。 |
| **失焦与辅助色** | \--ak-text-muted | \#8A8A8A | 禁用状态、背景数据流代码、次要说明文本。 |
| **全息网格投影** | \--ak-matrix-grid | rgba(255, 255, 255, 0.05) | 作为背景纹理，模拟战术地图或数据终端的坐标系1。 |

在CSS架构中，应当将基础色值与语义变量分离，以确保后续如“莱塔尼亚模式”或“卡西米尔模式”的无缝切换。通过在:root或特定的data-theme属性上重写这些语义变量，可以实现界面的瞬时重绘，而无需修改任何组件级别的代码5。

### **工业化排版与字体引擎**

排版是“舟味”美学的灵魂。游戏内极少使用圆润或卡通风格的字体，而是大量采用等宽字体、无衬线几何字体，并通过增加字间距（Tracking）和强制大写（Uppercase）来强化机械感与系统指令感。

| 字体分类与名称 | Web端替代方案/回退字体 | 核心应用场景与处理技巧 | 数据来源参考 |
| :---- | :---- | :---- | :---- |
| **Bender** | Roboto Mono, Share Tech Mono | HUD数据面板、等级显示、倒计时。需配合大字间距与加粗处理。 | 6 |
| **Novecento Wide** | Montserrat, Arial Black | 阵营英文代号、大型标题。极度拉宽的字形自带极强的压迫感与现代感。 | 6 |
| **Nuber Next DemiBold** | Oswald, Barlow Condensed | 剧情文本对话、副标题。瘦长的字形在有限空间内能容纳更多信息。 | 6 |
| **方正雅宋 (FZYaSong)** | Noto Serif SC, SimSun | 具有东方或复古元素的活动（如将进酒、画中人），形成古典与科技的冲突美学。 | 1 |
| **思源黑体 (Source Han Sans)** | Noto Sans SC, Microsoft YaHei | 中文正文的绝对基石，提供工业级的高清晰度与阅读体验。 | 1 |

在Web应用中，应当通过@font-face精确引入这些字体，并建立严格的排版类（Typography Classes）。例如，针对HUD数字面板的专属样式应当强制设定等宽特性，以确保数值在动态变化时不会引发整个UI容器的抖动。这种细节上的严谨是复现其精细交互体验的基础。

## **几何裁切与边缘重构：CSS clip-path 的深度应用**

《明日方舟》UI设计最显著的特征之一是全面拒绝默认的圆角矩形（Border-radius）。无论是按钮、信息卡片还是导航栏，均大量使用了切角（Chamfered corners）、斜边（Beveled edges）和平行四边形（Parallelograms）。这种设计语言直接来源于军工设备与硬核科幻设定，赋予了界面极强的物理切割感1。  
在Web开发中，实现这一效果的唯一最佳实践是使用CSS的clip-path属性12。该属性允许开发者通过多边形坐标（Polygon）在元素上绘制出任意复杂的几何边界。

### **平行四边形与动态切角的三角函数计算**

为了创建一个边缘倾斜的平行四边形按钮，同时保证其在不同屏幕宽度下倾斜角度保持绝对一致，不能简单地使用百分比来定义clip-path的顶点，而必须结合CSS的calc()函数与固定像素偏移量14。  
如果需要一个底边水平、两侧向右倾斜15度的平行四边形，假设容器高度为已知变量，偏移量即可通过三角函数计算得出：偏移量 \= tan(15°) \* 高度。

CSS  
.ak-parallelogram-btn {  
  /\* 假设按钮高度为40px，tan(15°)约为0.267，偏移量约为11px \*/  
  \--angle-offset: 12px;   
  clip-path: polygon(  
    var(--angle-offset) 0%,   
    100% 0%,   
    calc(100% \- var(--angle-offset)) 100%,   
    0% 100%  
  );  
  background-color: var(--ak-surface-elevated);  
  color: var(--ak-text-main);  
  padding: 12px 32px;  
  text-transform: uppercase;  
  font-family: var(--ak-font-display);  
  transition: clip-path 0.3s cubic-bezier(0.19, 1, 0.22, 1), background-color 0.3s;  
}

/\* 交互状态：在悬停时改变切角深度，形成机械咬合的错觉 \*/  
.ak-parallelogram-btn:hover {  
  \--angle-offset: 18px;  
  background-color: var(--ak-brand-primary);  
}

### **边框渲染与伪元素的融合策略**

clip-path的一个核心技术痛点在于，它会连同元素的边框（Border）和外阴影（Box-shadow）一并裁切掉13。然而，在明日方舟的UI中，带有发光边框的切角卡片比比皆是。为了在Web端完美复现这一矛盾的视觉需求，必须借助伪元素（::before 或 ::after）构建多层渲染架构16。  
以下代码展示了如何构建一个经典的右下角缺角、且带有高亮边框的干员信息面板：

CSS  
.ak-operator-panel {  
  position: relative;  
  width: 300px;  
  height: 150px;  
  background-color: transparent;  
  /\* 外部容器不进行裁切，仅用于定位和承载结构 \*/  
}

.ak-operator-panel::before {  
  content: '';  
  position: absolute;  
  inset: 0;  
  background-color: var(--ak-surface-base);  
  /\* 定义右下角裁切20px的路径 \*/  
  clip-path: polygon(  
    0 0,   
    100% 0,   
    100% calc(100% \- 20px),   
    calc(100% \- 20px) 100%,   
    0 100%  
  );  
  /\* 通过比背景略大一点的渐变色伪元素充当边框 \*/  
  background-image: linear-gradient(var(--ak-surface-elevated), var(--ak-surface-elevated)),   
                    linear-gradient(135deg, var(--ak-brand-warning) 0%, transparent 100%);  
  background-origin: border-box;  
  background-clip: content-box, border-box;  
  border: 2px solid transparent;  
}

这种利用渐变叠加与多重背景裁切的技术，能够在确保性能的前提下，完美模拟出高科技终端面板边缘的光源反射质感。

## **工业纹理与空间交互：动态视效的代码解析**

明日方舟的动效设计坚决排斥了传统互联网产品中常见的Q弹（Bouncy）效果，转而追求具有机械干涉感、高响应速度和物理空间感的交互反馈。这要求在编写CSS动画时，必须高度自定义贝塞尔曲线（Cubic-bezier），以模拟快门开合、数据瞬间传输的视觉残留。

### **工业警示条纹的纯CSS渲染**

在资源加载、危险区域指示以及按钮的激活状态中，黄黑相间或单色透明相间的警示条纹（Warning Stripes）是极具标志性的元素。为保证其在任何缩放比例下的绝对清晰，禁止使用图片切图，必须采用纯CSS的repeating-linear-gradient结合关键帧动画实现17。

CSS  
.ak-warning-stripe-bar {  
  width: 100%;  
  height: 8px;  
  background: repeating-linear-gradient(  
    \-45deg,  
    var(--ak-brand-warning),  
    var(--ak-brand-warning) 12px,  
    transparent 12px,  
    transparent 24px  
  );  
  background-size: 34px 100%; /\* 保证动画循环的无缝衔接 \*/  
  animation: ak-stripe-flow 1.5s linear infinite;  
}

@keyframes ak-stripe-flow {  
  0% { background-position: 0 0; }  
  100% { background-position: 34px 0; } /\* 位移距离等于图案周期的长度 \*/  
}

### **叙事内界面（Diegetic UI）的空间投影**

在《明日方舟：终末地》的美学分析中指出，UI不再是贴在屏幕表面的二维图层，而是以主角手腕为中心呈放射状铺展开来的全息投影，这种设计极大地增强了玩家的代入感1。  
在Web端的复杂仪表盘（Dashboard）设计中，可以通过引入CSS 3D变换（transform: perspective() 与 rotateX/Y）结合鼠标位置监听，复现这种空间视差效果（Parallax）20。  
当鼠标在屏幕上移动时，通过JavaScript计算出光标相对于屏幕中心的坐标，并将偏差值映射为CSS变量，进而驱动整个UI容器产生微妙的倾斜。配合box-shadow的动态偏移，可以在二维的网页上渲染出极其逼真的悬浮全息面板，使浏览网页的用户获得犹如操作PRTS主机的沉浸式体验。

## **案例解构：常规Web界面的“舟化”重构**

为直观展示上述底层技术的应用，本节将针对用户查询中提供的界面截图进行深入分析，并提出具体的代码级重构方案。

### **原生界面特征分析**

用户提供的截图展示了一个非常典型的现代轻量化Web导航列表。其视觉特征包括：

1. **底色与质感：** 使用了极浅的青灰/薄荷绿（约\#F4F9F8）作为页面背景，卡片使用纯白背景。  
2. **形态特征：** 所有的列表项（如“铅笔素描效果”、“纹理改色方法”等）均采用了极大的圆角属性（border-radius），呈现出柔和、无害的包裹感。  
3. **排版体系：** 中规中矩的深灰色非等宽无衬线中文字体，附带标准格式的日期文本（如2026-05-30）。列表项右侧带有一个圆形包裹的右向箭头。  
4. **交互控件：** 底部中心悬浮着一个包含图标和“导航”文字的胶囊状（Pill-shaped）按钮，带有柔和的漫反射投影。

### **核心矛盾与重构逻辑**

该截图所代表的“亲和力驱动（Affinity-driven）”设计理念与《明日方舟》所代表的“秩序与机能驱动（Function-driven）”美学在核心哲学上是完全背道而驰的。为了将该界面“舟化”（PRTS终端风格化），必须执行以下颠覆性的重构：

1. **色彩反转与材质替换：** 将明亮的背景替换为深邃的工业基底色。卡片摒弃纯白，转而使用带有微弱透明度的深灰色，并配合高对比度的亮色边框以彰显数字感。  
2. **摧毁圆角，引入裁切：** 彻底抹除border-radius。使用clip-path对所有卡片的左上角或右下角进行锐利的几何切割，形成不规则的机械装甲拼装感。  
3. **重构信息层级：** 放大日期数据，强制使用Bender或类似机能字体，并通过字重对比（加粗日期，弱化标题的某些部分）增强系统面板的冰冷感。右侧箭头应修改为锋利的倒角V型符号（Chevron）。  
4. **悬浮底栏的战术化：** 将底部的胶囊按钮重塑为一个倾斜的、带有扫描线动效的战术控制终端节点。

### **代码级重构实现指南**

以下代码演示了如何将截图中的某一个列表项重塑为Arknights风格的战术数据条目：

HTML  
\<div class="ak-tactical-list-item"\>  
  \<div class="ak-item-decorator-line"\>\</div\>  
  \<div class="ak-item-content"\>  
    \<div class="ak-item-title"\>铅笔素描效果 \<span\>\</span\>\</div\>  
    \<div class="ak-item-date"\>2026.05.30\</div\>  
  \</div\>  
  \<div class="ak-item-action"\>  
    \<svg viewBox="0 0 24 24" class="ak-chevron"\>\<path d="M5 3l14 9-14 9v-4l8-5-8-5z"/\>\</svg\>  
  \</div\>  
\</div\>

CSS  
/\* CSS 深度重构 \*/  
.ak-tactical-list-item {  
  position: relative;  
  display: flex;  
  align-items: center;  
  justify-content: space-between;  
  padding: 16px 24px;  
  margin-bottom: 12px;  
  background: rgba(30, 30, 30, 0.85); /\* 深色半透明玻璃态基底 \*/  
  backdrop-filter: blur(8px);  
  border-top: 1px solid rgba(255, 255, 255, 0.1);  
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);  
  /\* 核心重构：使用裁切砍掉左上角和右下角，形成锐利倒角 \*/  
  clip-path: polygon(  
    12px 0,   
    100% 0,   
    100% calc(100% \- 12px),   
    calc(100% \- 12px) 100%,   
    0 100%,   
    0 12px  
  );  
  transition: all 0.2s cubic-bezier(0.19, 1, 0.22, 1);  
  cursor: pointer;  
}

/\* 左侧装饰性黄线，模拟游戏内常见的机能分界线 \*/  
.ak-item-decorator-line {  
  position: absolute;  
  left: 0;  
  top: 0;  
  bottom: 0;  
  width: 4px;  
  background-color: var(--ak-brand-warning);  
  opacity: 0.5;  
  transition: opacity 0.2s;  
}

.ak-item-title {  
  font-family: var(--ak-font-body);  
  color: var(--ak-text-main);  
  font-size: 1.1rem;  
  font-weight: 600;  
  letter-spacing: 2px;  
}

/\* 附加极小的英文系统代号，增强UI密度与设定感 \*/  
.ak-item-title span {  
  font-family: var(--ak-font-hud);  
  font-size: 0.7rem;  
  color: var(--ak-text-muted);  
  margin-left: 8px;  
}

.ak-item-date {  
  font-family: var(--ak-font-hud);  
  color: var(--ak-text-muted);  
  font-size: 0.9rem;  
  margin-top: 4px;  
}

.ak-chevron {  
  width: 24px;  
  height: 24px;  
  fill: var(--ak-text-muted);  
  transition: transform 0.2s, fill 0.2s;  
}

/\* 悬浮交互：颜色突变与几何位移，展现机械干涉感 \*/  
.ak-tactical-list-item:hover {  
  background: rgba(42, 42, 42, 0.95);  
  transform: translateX(8px); /\* 整体向右产生硬直位移 \*/  
}

.ak-tactical-list-item:hover.ak-item-decorator-line {  
  opacity: 1;  
  box-shadow: 0 0 8px var(--ak-brand-warning);  
}

.ak-tactical-list-item:hover.ak-chevron {  
  fill: var(--ak-brand-warning);  
  transform: scale(1.2);  
}

通过上述基于CSS的彻底改造，原本圆润、人畜无害的列表便被注入了冷峻的战术终端灵魂。原图底部的胶囊状导航按钮，则应彻底放弃border-radius: 50px的设计，转而使用平行四边形结构，配合绝对定位与高度模糊的底层遮罩，将其打造为悬浮在数据流上方的总控模块。

## **终极交付物：明日方舟风格Web UI底层设计Prompt指南**

基于对前述美学理论、色彩映射、几何计算以及空间动态效果的全面提纯，以下提供一份完整的Markdown格式Prompt指南。该文件旨在作为开发者与AI编程助手（如GitHub Copilot、Cursor或任何大语言模型）之间的底层协议。只要向AI输入此Prompt，即可确保其后续生成的任何前端代码均严格符合《明日方舟》的美学法则。

# **核心协议：PRTS 战术终端前端开发约束体系 (Arknights UI Design System Directives)**

## **1\. 角色与任务目标**

你现在是一位精通Web前端工程与视觉特效的高级UI/UX架构师，专门负责构建具有高度风格化的「战术终端」与「科幻操作面板」。你的任务是根据我的需求，生成高质量的HTML、CSS与JavaScript代码，完美重现《明日方舟》及其衍生作品（含终末地）的UI美学。

## **2\. 核心美学哲学与禁忌法则**

* **风格基调：** 工业废土、极端理性、机械机能风（Techwear）、全息数据投影。  
* **排版原则：** 拒绝圆润与可爱。信息呈现必须具有高密度的秩序感。英文字母多用大写（Uppercase）配合较宽的字间距（Letter-spacing）。  
* **几何禁忌：** **绝对禁止**使用传统的 border-radius 构建圆角矩形或正圆形（除非是头像或特定的雷达扫描件）。所有的卡片、按钮、面板必须包含倒角（Chamfer）、切边（Bevel）或斜面（Skew）。  
* **交互禁忌：** 拒绝软绵绵的 ease-in-out 缓动动画。必须使用突进式、机械干涉感极强的贝塞尔曲线（如 cubic-bezier(0.19, 1, 0.22, 1\) 或 steps() 函数）。

## **3\. 全局CSS变量基座（Design Tokens）**

所有你生成的CSS代码，涉及色彩与字体的部分，必须引用或基于以下自定义属性架构进行扩展，严禁在组件内部硬编码散装的十六进制颜色代码：css  
:root {  
/\* \[基础环境层 \- 模拟物理终端硬件面板\] */ \--prts-surface-0: \#0D0D0D; \--prts-surface-1: \#1A1A1A; \--prts-surface-2: \#262626; \--prts-surface-glass: rgba(30, 30, 30, 0.7); /* 用于配合 backdrop-filter \*/  
/\* \[战术指令色 \- 模拟发光二极管与全息投影\] */ \--prts-brand-rhodes: \#016D8D; /* 罗德岛基础权限蓝 */ \--prts-accent-warning: \#FFC53D; /* 终端警告/选中高亮黄 */ \--prts-accent-danger: \#E53935; /* 破坏性操作/敌对方红 */ \--prts-accent-success: \#8FC342; /* 生命体征/完成绿 \*/  
/\* \[全息排版系统\] \*/  
\--prts-text-primary: \#F4F5F8;  
\--prts-text-secondary: \#9E9E9E;  
\--prts-text-disabled: \#555555;  
\--prts-font-hud: 'Bender', 'Share Tech Mono', 'Roboto Mono', monospace; /\* 用于数字、坐标、编号 */ \--prts-font-display: 'Novecento Wide', 'Oswald', sans-serif; /* 用于大型英文字母装饰标题 */ \--prts-font-body: 'Noto Sans SC', 'Microsoft YaHei', sans-serif; /* 中文正文基石 \*/  
/\* \[切角参数\] \*/  
\--prts-corner-cut-sm: 8px;  
\--prts-corner-cut-md: 16px;  
\--prts-corner-cut-lg: 32px;  
}

\#\# 4\. 核心UI构建方程式（代码实现要求）

\#\#\# 4.1 几何切角生成公式 (The Clip-Path Formula)  
当你被要求生成任何容器（Button, Card, Dialog）时，默认应用以下 \`clip-path\` 模板之一。  
\- \*\*模板A（左上/右下斜切）：\*\*  
  \`clip-path: polygon(var(--prts-corner-cut-md) 0, 100% 0, 100% calc(100% \- var(--prts-corner-cut-md)), calc(100% \- var(--prts-corner-cut-md)) 100%, 0 100%, 0 var(--prts-corner-cut-md));\`  
\- \*\*边框处理：\*\* 由于 \`clip-path\` 会裁掉 CSS 原生的 \`border\`，如果我要求面板带有发光边框，你必须使用伪元素 (\`::before\`) 铺满底层，利用 \`background\` 配合与容器相同的切角来模拟出 1px 或 2px 的边框效果。

\#\#\# 4.2 警示条纹与工业纹理 (Industrial Stripes)  
加载条、进度条、或者高危操作面板的背景装饰，请使用纯CSS生成工业条纹：  
\`\`\`css  
.prts-warning-texture {  
  background: repeating-linear-gradient(  
    \-45deg,  
    var(--prts-accent-warning),  
    var(--prts-accent-warning) 10px,  
    var(--prts-surface-0) 10px,  
    var(--prts-surface-0) 20px  
  );  
}

### **4.3 装饰性废土科技元素 (Greebles)**

为了提升“舟味”，在你的HTML结构中，主动为组件添加一些不影响主逻辑的装饰性节点（Greebles），例如：

* 左上角极小字号的随机数字代码（如 SYS-RD-01）。  
* 底部紧贴的一根极细的亮色进度线。  
* 在组件背后通过绝对定位放置半透明、极大的阵营Logo水印或机能风格十字准星瞄准图标。

### **4.4 动画与交互映射 (Motion Protocol)**

* **悬停反应（Hover）：** 禁止简单的透明度渐变。应当引发强烈的视觉重组，如：底色瞬间反转、伪元素的错位产生故障感（Glitch effect）、字体间距（Letter-spacing）瞬时变大、或者警示条纹开始无限流动。  
* **载入动画（Entrance）：** 使用 transform: translateX() 配合极高的速度（如 0.2s），辅以 opacity，模拟数据块从屏幕边缘硬直砸入指定位置的视觉效果。

## **5\. 指令执行范例**

当我下达指令（例如：“帮我写一个用户登录表单”）时，你必须：

1. 用黑色极简主题作为网页背景。  
2. 将表单外框设计为带有左上角极大切角（至少40px）的装甲护盾形状。  
3. 输入框（Input）底部必须有一条聚焦时会从中心向两侧展开的发光下划线，且输入框背景为极度透明的灰色玻璃态。  
4. 提交按钮不能是规矩的矩形，应当是一个平行四边形，悬停时触发内部代码指令扫描的特效。  
5. 整体排版注入大量由Bender字体渲染的无意义辅助坐标数字。

\*\*\*

这份底层指南不仅是对《明日方舟》视觉特征的总结，更是将其设计哲学转化为前端工程规范的桥梁。无论是针对独立的UI组件开发，还是构建如《终末地》般复杂的全景式数据可视化操作平台，严格遵循此架构协议均能确保最终的编译产物呈现出纯正、严谨且富有张力的工业末世科幻美学。

#### **引用的著作**

1. 明日方舟UI美学.docx  
2. Theme variables \- Core concepts \- Tailwind CSS, 访问时间为 六月 2, 2026， [https://tailwindcss.com/docs/theme](https://tailwindcss.com/docs/theme)  
3. How CSS Variables Power the NYS Design System, 访问时间为 六月 2, 2026， [https://designsystem.ny.gov/updates/css-variables/](https://designsystem.ny.gov/updates/css-variables/)  
4. arknights-ui/index.html at master \- GitHub, 访问时间为 六月 2, 2026， [https://github.com/mashirozx/arknights-ui/blob/master/index.html](https://github.com/mashirozx/arknights-ui/blob/master/index.html)  
5. Building a Themed Design System with Tailwind and CSS variables for React and Next.JS apps | by Andriy Vl | Medium, 访问时间为 六月 2, 2026， [https://medium.com/@andriy.vl/building-a-themed-design-system-with-tailwind-and-css-variables-for-react-and-next-js-apps-2df0ff783440](https://medium.com/@andriy.vl/building-a-themed-design-system-with-tailwind-and-css-variables-for-react-and-next-js-apps-2df0ff783440)  
6. What font does Arknights use? \- Reddit, 访问时间为 六月 2, 2026， [https://www.reddit.com/r/arknights/comments/j64pci/what\_font\_does\_arknights\_use/](https://www.reddit.com/r/arknights/comments/j64pci/what_font_does_arknights_use/)  
7. TimWangZi/The-font-of-Arknights \- 明日方舟中的字体 \- GitHub, 访问时间为 六月 2, 2026， [https://github.com/TimWangZi/The-font-of-Arknights](https://github.com/TimWangZi/The-font-of-Arknights)  
8. How to make a fake Arknights leak \- Reddit, 访问时间为 六月 2, 2026， [https://www.reddit.com/r/arknights/comments/y7pjgu/how\_to\_make\_a\_fake\_arknights\_leak/](https://www.reddit.com/r/arknights/comments/y7pjgu/how_to_make_a_fake_arknights_leak/)  
9. May makakatulong ba sa akin na malaman kung anong klaseng font ang ginamit dito??, 访问时间为 六月 2, 2026， [https://www.reddit.com/r/Endfield/comments/1rzgaur/can\_someone\_help\_me\_identify\_what\_type\_of\_font/?tl=fil](https://www.reddit.com/r/Endfield/comments/1rzgaur/can_someone_help_me_identify_what_type_of_font/?tl=fil)  
10. FZYaSong × Source Han Sans【General Font Of Arknights】, 访问时间为 六月 2, 2026， [https://steamcommunity.com/sharedfiles/filedetails/?l=norwegian\&id=2902882989](https://steamcommunity.com/sharedfiles/filedetails/?l=norwegian&id=2902882989)  
11. FZYaSong × Source Han Sans【General Font Of Arknights】 \- Steam Community, 访问时间为 六月 2, 2026， [https://steamcommunity.com/sharedfiles/filedetails/?l=swedish\&id=2902882989](https://steamcommunity.com/sharedfiles/filedetails/?l=swedish&id=2902882989)  
12. clip-path CSS property \- MDN Web Docs, 访问时间为 六月 2, 2026， [https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/clip-path](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/clip-path)  
13. Tricks to Cut Corners Using CSS Mask and Clip-Path Properties, 访问时间为 六月 2, 2026， [https://css-tricks.com/cut-corners-using-css-mask-and-clip-path-properties/](https://css-tricks.com/cut-corners-using-css-mask-and-clip-path-properties/)  
14. Consistent Diagonal Clipping with CSS \- NewCity, 访问时间为 六月 2, 2026， [https://www.insidenewcity.com/consistent-diagonal-clipping-with-css/](https://www.insidenewcity.com/consistent-diagonal-clipping-with-css/)  
15. pseudo-element affect clip-path \- Stack Overflow, 访问时间为 六月 2, 2026， [https://stackoverflow.com/questions/38792767/pseudo-element-affect-clip-path](https://stackoverflow.com/questions/38792767/pseudo-element-affect-clip-path)  
16. 如何用CSS实现带特殊切角的按钮？ \- 火山引擎, 访问时间为 六月 2, 2026， [https://www.volcengine.com/article/531993](https://www.volcengine.com/article/531993)  
17. Stripes in CSS \- CSS-Tricks, 访问时间为 六月 2, 2026， [https://css-tricks.com/stripes-css/](https://css-tricks.com/stripes-css/)  
18. linear-gradient() CSS function \- MDN Web Docs \- Mozilla, 访问时间为 六月 2, 2026， [https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/gradient/linear-gradient](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/gradient/linear-gradient)  
19. 5 ways to implement a striped background with CSS only \- LogRocket Blog, 访问时间为 六月 2, 2026， [https://blog.logrocket.com/5-ways-implement-striped-background-css-only/](https://blog.logrocket.com/5-ways-implement-striped-background-css-only/)  
20. Create a parallax effect when the mouse moves \- DEV Community, 访问时间为 六月 2, 2026， [https://dev.to/clementgaudiniere/create-a-parallax-effect-when-the-mouse-moves-3km0](https://dev.to/clementgaudiniere/create-a-parallax-effect-when-the-mouse-moves-3km0)