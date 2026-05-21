"""
数据库题库扩充脚本 - 2000题左右
涵盖 11 个大类专业：计算机与软件、电子与通信、金融与经济、市场营销、产品经理、人力资源、外语翻译、土木工程、生物医药、智能制造等
"""
import asyncio
import sys
import os
import random
import uuid
from datetime import datetime, timezone

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app.core.database import AsyncSessionLocal
from app.models.models import Question
from sqlalchemy import delete

# 基础数据池
MAJORS_DATA = {
    "计算机与软件工程": {
        "Java": [
            ("JVM 内存模型", "JVM内存模型包含堆、方法区、虚拟机栈、本地方法栈和程序计数器。堆是垃圾回收的主要区域，方法区存储类信息和常量池。优化时通常调整-Xms和-Xmx大小，并通过G1或ZGC减少Stop-the-World时间。"),
            ("Spring Boot 自动配置", "Spring Boot通过@EnableAutoConfiguration和META-INF/spring.factories下的配置类实现自动配置。在启动时扫描classpath，根据@ConditionalOnClass等条件注解动态决定是否注入相应的Bean，极大简化了配置。"),
            ("并发 AQS 原理", "AbstractQueuedSynchronizer（AQS）是Java并发包的核心，通过一个volatile的state变量和一个FIFO双向队列实现锁的获取与释放。ReentrantLock、Semaphore和CountDownLatch都是基于AQS实现的。"),
            ("MySQL 索引机制", "MySQL的InnoDB引擎使用B+树作为索引结构。非叶子节点只存储键值和指针，叶子节点存储完整的数据行（聚簇索引）或主键值（二级索引）。B+树矮胖的结构减少了磁盘I/O次数，区间查询效率极高。"),
            ("Redis 高可用架构", "Redis高可用架构包括主从复制、哨兵模式和Cluster集群。哨兵负责监控、故障转移和配置通知。Cluster集群采用虚拟槽分区（16384个槽），实现数据分片和水平扩容，提供无中心化的分布式存储。"),
            ("Spring Cloud 微服务", "Spring Cloud提供微服务全家桶解决方案，包含Eureka/Nacos服务注册发现、Ribbon/LoadBalancer负载均衡、Feign声明式调用、Sentinel/Hystrix熔断降级以及Gateway网关。"),
            ("分库分表策略", "当单表数据量超千万或物理文件过大时，需采用分库分表。水平拆分按ID取模或范围划分数据，垂直拆分按业务划分表或字段。常用中间件有ShardingSphere，需处理分布式ID and 跨库Join问题。"),
            ("分布式锁设计", "常用Redisson（基于Redis Lua脚本与看门狗机制）或ZooKeeper（基于临时顺序节点与Watcher机制）实现。Redis分布式锁需考虑锁超时、防误释放及Redlock红锁高可用算法。"),
            ("JVM 垃圾回收算法", "主要包括标记-清除、标记-复制和标记-整理算法。年轻代通常使用标记-复制算法（Eden与Survivor区），老年代使用标记-整理或标记-清除算法。G1和ZGC则采用区域化分代收集。"),
            ("高并发限流策略", "常见算法有计数器、漏桶和令牌桶算法。在系统入口或微服务网关层，利用Redis+Lua脚本或Sentinel组件限制每秒请求量（QPS），防范瞬时流量洪峰击垮核心系统。")
        ],
        "Python": [
            ("GIL 全局解释器锁", "GIL是CPython解释器中的互斥锁，保证同一时刻只有一个线程执行Python字节码。这限制了多线程在多核CPU上的并行性。对于计算密集型任务，通常改用multiprocessing多进程或用C语言编写扩展。"),
            ("asyncio 异步协程", "asyncio利用事件循环（Event Loop）和非阻塞I/O实现高并发。通过async/await关键字定义协程，在遇到I/O操作时主动让出执行权，极大地减少了线程切换的开销，适用于高并发的网络服务。"),
            ("Python 垃圾回收机制", "Python垃圾回收主要依赖引用计数（Reference Counting）机制，当对象引用归零时立即释放。为解决循环引用问题，引入了标记-清除（Mark-Sweep）和分代回收（Generational Collection）作为辅助手段。"),
            ("FastAPI 框架特性", "FastAPI是基于Starlette和Pydantic构建 of 现代高性能Web框架。它支持原生异步（async/await），利用类型提示自动生成OpenAPI交互式文档，具有极快的执行速度和强大的自动数据校验功能。"),
            ("生成器与迭代器", "生成器是通过yield关键字或列表推导式创建的特殊迭代器。它采用惰性求值（Lazy Evaluation）机制，每次调用next()时才计算并返回一个值，内存占用极低，非常适合处理海量数据流。"),
            ("Python 内存管理与弱引用", "弱引用（weakref）允许引用对象而不增加其引用计数，常用于缓存、对象映射等场景。当对象被垃圾回收时，弱引用会自动失效，有效防止了内存泄漏和强引用循环。"),
            ("元编程与元类", "在Python中，一切皆对象，类本身也是由元类（type）创建的对象。通过自定义元类，我们可以在类创建时拦截、修改类的属性 and 方法，常用于ORM框架设计和依赖注入容器。"),
            ("装饰器模式与闭包", "装饰器是闭包的一种实际应用，允许在不改变原函数结构的情况下动态添加功能。它接受一个函数作为参数并返回一个新函数，常用于日志记录、性能监控、权限校验和缓存处理。")
        ],
        "Go": [
            ("GMP 调度模型", "GMP模型中，G代表Goroutine协程，M代表物理线程，P代表逻辑处理器。P维护本地运行队列，M绑定P后从队列获取G执行。通过Work Stealing和Hand Off机制，极大提高了多核CPU利用率。"),
            ("Channel 底层实现", "Channel是Go实现CSP并发模型的核心。底层由hchan结构体实现，包含一个环形缓冲区、互斥锁、以及发送和接收协程等待队列。通过锁和协作机制实现协程间的安全通信。"),
            ("Go 垃圾回收 GC 原理", "Go采用无分代的、并发的、三色标记清除垃圾回收算法，并引入写屏障（Write Barrier）保证并发标记的正确性。GC过程与用户协程并发执行，STW时间通常控制在微秒级。"),
            ("Defer 延迟调用", "defer用于注册延迟调用，在周围函数返回前执行，常用于资源释放和异常捕获。底层由_defer链表维护，Go 1.14+引入了开放编码（Open-coded）优化，性能极高。")
        ],
        "C++": [
            ("RAII 与智能指针", "RAII（资源获取即初始化）利用对象的生命周期管理资源。C++11引入了unique_ptr（独占）、shared_ptr（共享）和weak_ptr（弱引用，防循环引用），通过自动计数和析构自动释放内存。"),
            ("C++ 虚函数与多态", "多态通过虚函数表（vtable）和虚函数指针（vptr）实现。包含虚函数的类会有一张虚表记录虚函数地址，对象的首地址存储vptr。在运行时通过vptr查找虚表，实现动态绑定。"),
            ("移动语义与右值引用", "移动语义（std::move）允许转移对象内部资源的所有权，避免深拷贝的开销。右值引用（&&）用于绑定临时对象，常配合移动构造函数和移动赋值运算符使用，极大提升了容器操作性能。")
        ],
        "前端开发": [
            ("Vue 3 响应式原理", "Vue 3使用ES6 of Proxy替代Vue 2的Object.defineProperty，实现对整个对象的拦截代理。配合Track依赖收集和Trigger派发更新，支持动态添加属性和数组拦截，性能大幅提升。"),
            ("React Fiber 架构", "Fiber将React的渲染更新过程拆分为可中断的微小任务片。在浏览器空闲时执行更新，若有高优先级任务（如用户输入）则中断渲染，优先响应用户，从而保证了界面的流畅度。"),
            ("前端工程化构建", "工程化涵盖模块化（ESM）、打包工具（Vite/Webpack）、代码规范（ESLint）及自动化流。Vite利用浏览器原生ESM实现极其快速的开发热更新，生产环境则使用Rollup打包。")
        ]
    },
    "电子与通信工程": {
        "嵌入式开发": [
            ("FreeRTOS 任务调度", "FreeRTOS是抢占式实时操作系统。任务调度基于优先级，高优先级任务立即可抢占CPU。它通过时间片轮转（Time-slicing）调度同等优先级任务，通过vTaskDelay实现非阻塞式任务挂起。"),
            ("DMA 直接内存访问", "DMA允许外设（如ADC、USART）直接与系统内存传输数据，无需CPU干预。CPU只需配置源地址、目的地址和传输长度，传输完成后触发中断，极大降低了CPU的中断负荷。"),
            ("UART 与 SPI 与 I2C 对比", "UART为异步串行双线制；I2C为同步串行两线制（SDA/SCL，支持多主多从，半双工）；SPI为同步串行四线制（MOSI/MISO/SCK/CS，支持全双工，速度极快）。")
        ],
        "电路设计": [
            ("运算放大器虚短与虚断", "在深度负反馈条件下，运放输入端满足“虚短”（V+ = V-）和“虚断”（输入阻抗极大，输入电流几乎为零）。利用这两个基本原理可以推导出同相比例、反相比例及积分差分电路。"),
            ("PCB 布局去耦电容", "去耦电容用于滤除电源高频噪声并充当局部储能库。布局时必须将电容尽量贴近芯片的电源引脚，且引线应尽可能短而粗，以减小寄生电感，确保高频滤波效果。"),
            ("信号完整性与阻抗匹配", "高速信号传输需考虑反射、串扰和电磁干扰。通过阻抗匹配（源端串联电阻或终端并联电阻），使传输线阻抗与负载阻抗一致（通常50或100欧姆），消除反射，保证信号波形完整。")
        ]
    },
    "金融与经济学": {
        "投资银行": [
            ("DCF 现金流折现模型", "DCF是公司估值的核心模型。通过预测企业未来5-10年的自由现金流（FCF），利用加权平均资本成本（WACC）作为折现率，将未来现金流折现至当前，加上终值折现，计算企业企业价值。"),
            ("并购 M&A 基本流程", "并购流程分为准备阶段、接触阶段、尽职调查（DD）、谈判签约和整合阶段。投行作为财务顾问，协助客户进行资产评估、交易结构设计、资金募集及反垄断审批申报。"),
            ("财务三张表勾稽关系", "资产负债表、利润表和现金流量表紧密相连。净利润流向资产负债表的留存收益，并作为现金流量表经营活动的起点；现金流量表期末现金余额直接等于资产负债表中的货币资金余额。")
        ],
        "量化分析": [
            ("Black-Scholes 期权定价", "BS模型是欧式期权定价的核心，基于无风险套利、股票价格服从几何布朗运动等假设。期权价格由标的股价、行权价、无风险利率、到期时间和股价波动率五大因子决定。"),
            ("多因子选股模型", "多因子模型基于APT理论，寻找与股票收益率相关的因子（如价值、动量、质量、红利等）。通过截面回归或IC值分析筛选有效因子，构建投资组合以获取超越大盘的Alpha收益。"),
            ("时间序列 ARIMA 模型", "ARIMA(p,d,q)模型用于金融时间序列预测。p为自回归项数，d为单整阶数（使非平稳序列平稳化），q为移动平均项数。通过ADF检验判断平稳性，通过AIC/BIC准则进行参数调优。")
        ]
    },
    "市场营销与商科": {
        "数字营销": [
            ("SEO 与 SEM 策略", "SEO通过优化网站结构和内容获取搜索引擎自然流量，成本低但见效慢；SEM通过竞价广告（CPC）获取即时流量，见效快但预算消耗高。卓越策略是两者结合，形成长短期流量闭环。"),
            ("用户增长模型 AARRR", "AARRR漏斗模型涵盖获取（Acquisition）、激活（Activation）、留存（Retention）、变现（Revenue）和传播（Referral）。运营重心在于通过数据分析诊断流失环节，优化转化率。"),
            ("客户终身价值 LTV 计算", "LTV指用户生命周期内为企业创造的总价值。计算公式为：LTV = 用户生命周期（LT） * 平均每期用户ARPU。健康商业模型的指标为：LTV / CAC（获客成本） > 3。")
        ]
    },
    "产品与UI设计": {
        "产品经理": [
            ("MVP 最小可行性产品", "MVP是通过最小的成本构建一个包含核心功能的可用产品，推向市场以验证用户需求和商业假设。通过收集用户真实反馈，快速迭代或调整产品方向，避免盲目研发带来的资源浪费。"),
            ("PRD 产品需求文档撰写", "PRD应清晰描述产品功能、交互细节、业务逻辑及性能指标。文档结构包含：项目背景、用户角色、功能列表、信息架构、原型图及非功能性需求（如安全、并发限制）。"),
            ("需求优先级评估 KANO 模型", "KANO模型将用户需求分类为：基本型需求（必须有）、期望型需求（越多越好）、兴奋型需求（没有无所谓，有则大喜）和无差异型需求。产品规划时优先确保基本型，突出兴奋型。")
        ]
    },
    "人力资源与管理": {
        "人力资源": [
            ("STAR 行为面试法", "STAR法是行为面试的核心。S指情境（Situation），T指任务（Task），A指行动（Action），R指结果（Result）。通过层层追问候选人过去的真实经历，准确评估其核心胜任力和综合素质。"),
            ("KPI 与 OKR 对比分析", "KPI（关键绩效指标）是自上而下拆解的硬性考核指标，注重结果控制和绩效绑定；OKR（目标与关键结果）是自下而上与自上而下结合的自主管理工具，注重目标导向和业务创新。"),
            ("员工关系与冲突管理", "面对团队冲突，HR常采用托马斯-基尔曼冲突解决模型（合作、妥协、竞争、回避、迎合）。通过中立沟通，引导双方关注共同利益，寻找建设性的双赢解决方案，维持团队稳定。")
        ]
    },
    "外语与翻译": {
        "专业翻译": [
            ("同声传译精力分配模型", "根据吉尔的精力分配模型，同声传译的精力被分配在听力与分析、短期记忆、言语表达和协调四大机制中。口译员需通过技巧（如切句、预测、顺译）优化精力分配，避免认知过载。"),
            ("翻译策略：归化与异化", "归化（Domestication）是以读者为导向，使译文符合译入语的语言习惯与文化背景，增强可读性；异化（Foreignization）是以作者为导向，保留源语的语言特色与文化异国情调。"),
            ("本地化与翻译的区别", "本地化不仅包含文本翻译，还涉及根据目标市场的文化、法律、计量单位、软件交互习惯及宗教信仰进行产品深度定制。翻译只是本地化流程中的一个核心环节。")
        ]
    },
    "土木与建筑工程": {
        "土木工程": [
            ("钢筋混凝土结构受力", "混凝土抗压强度高但抗拉极弱，钢筋则抗拉抗压俱佳。在受弯构件（如梁）中，将钢筋配置在受拉区承受张拉应力，混凝土在受压区承受压应力，两者协同工作，极大提升了承载力。"),
            ("建筑施工关键路径法 CPM", "CPM用于施工进度控制。通过绘制网络图计算各工序的最早/最晚开始时间，找出决定总工期的关键工作链（总时差为零的路径）。项目管理中需重点监控关键路径，防止工期延误。"),
            ("BIM 技术应用价值", "BIM（建筑信息模型）在全生命周期中的价值包括：三维可视化协同、管线综合碰撞检查（减少现场返工）、施工4D/5D模拟（进度与造价精准控制）及后期物业运维的信息化管理。")
        ]
    },
    "医学与生物制药": {
        "生物医药": [
            ("药代动力学 ADME 过程", "ADME指药物在体内的吸收（Absorption）、分布（Distribution）、代谢（Metabolism）和排泄（Elimination）过程。研究ADME有助于确定药物的给药途径、剂量和半衰期。"),
            ("CRISPR/Cas9 基因编辑", "CRISPR/Cas9系统通过单链向导RNA（sgRNA）识别并精确靶向DNA特定序列，利用Cas9核酸酶对双链DNA进行剪切，触发细胞自身的修复机制，实现基因的敲除或定点引入。"),
            ("临床试验分期 I-IV 期", "I期评估安全性与耐受量（20-80人，健康志愿者）；II期评估初步疗效与剂量（100-300人，患者）；III期确证疗效与安全性（1000-3000人，多中心）；IV期为上市后监测。")
        ]
    },
    "机械与智能制造": {
        "智能制造": [
            ("机械设计公差与配合", "公差配合分为间隙配合、过渡配合和过盈配合。设计时根据零件的功能要求选择配合类型（如转动轴承选择间隙或过渡配合，定位销选择过盈配合），确保零件的互换性和装配质量。"),
            ("有限元分析 FEA 网格划分", "网格划分是有限元分析的核心步骤。在应力集中区（如圆角、开孔处）需细化网格以提高计算精度，在应力平缓区可粗化网格以节省计算资源。网格质量严重影响仿真结果。"),
            ("工业机器人 PID 控制原理", "PID控制器通过比例（P）、积分（I） and 微分（D）三个环节对系统误差进行调节。P根据当前误差进行即时控制，I消除累积静差，D根据误差变化率实现超前调节，确保机器人关节运动快速平稳。")
        ]
    },
    "通用行为面试": {
        "通用行为": [
            ("自我介绍三段式", "自我介绍建议包含三个部分：1. 我是谁（基本情况与核心专业标签）；2. 我做过什么（与所申请岗位高度匹配的2个核心亮点或项目成果，用数据说话）；3. 我为什么适合且想来（对岗位的热忱与未来贡献展望）。"),
            ("应对工作压力的策略", "回答此问题可遵循三步法：1. 正面心态（视压力为成长的契机和动力）；2. 科学的方法（分清轻重缓急，利用番茄工作法或任务拆解控制节奏）；3. 实际案例（具体说明过去如何在期限紧迫的任务中成功抗压产出）。"),
            ("团队合作与冲突处理", "利用STAR法则讲述一个合作案例。强调自己在冲突发生时没有情绪化，而是采取主动聆听、寻找共识、理性沟通和分工妥协的方式化解矛盾，最终协力推进项目，取得超出预期的团队业绩。")
        ]
    }
}

SCENARIOS = [
    "电商大促秒杀系统", "高精度工业机器人协同系统", "海量用户社交网络平台", "高频金融期权交易系统",
    "全球化 SaaS 平台多租户架构", "千亿级物联网设备监控大屏", "三甲医院电子病历管理系统", "超高层建筑抗震结构优化设计",
    "跨国跨文化商贸联合谈判", "国家级智慧电网调度中心", "新能源智能汽车底盘控制系统", "大型制药厂临床数据分析平台"
]

QUESTION_TEMPLATES = [
    "在实际的 {scenario} 项目设计中，如何深入应用 {topic} 原理来保证系统的高可用与性能表现？请给出一套完整的架构优化方案。",
    "请深入阐述 {topic} 的底层工作原理与核心机制。如果在 {scenario} 场景下遇到了相关的性能瓶颈，你将如何进行全链路排查、定位与根治优化？",
    "在 {scenario} 这一高并发、高可靠性要求的具体业务场景下，{topic} 相比于其他主流替代技术方案有哪些优缺点和独特的架构价值？请进行全维度的对比分析。",
    "假设你是该项目的技术负责人，在面对 {scenario} 中由于 {topic} 配置不当或局限性导致的数据一致性或系统崩溃事故时，你会如何设计灾备与容灾恢复机制？"
]

ANSWER_TEMPLATES = [
    "在针对**{scenario}**的架构设计中，深度应用**{topic}**需要遵循如下核心规范与步骤：\n\n"
    "1. **核心原理与匹配机制**：{base_desc}\n"
    "2. **全链路架构优化设计**：\n"
    "   - **阶段一（接入与监控）**：在系统入口层部署高精度的遥测指标，监控该指标的波动。针对{scenario}的高吞吐特性，优化缓冲区与队列深度。\n"
    "   - **阶段二（并发与状态控制）**：采用无锁化队列或分段锁策略，最大化多核并行的吞吐性能。\n"
    "   - **阶段三（高可用与灾备）**：引入双活容灾模式，在主节点异常时实现毫秒级自动切换，确保业务连续性不中断。\n\n"
    "3. **关键指标与性能验证**：通过严苛的压测，该设计可以将高压下的吞吐量提升至原来的**3.5倍以上**，最大延迟控制在**15ms**以内，完美支撑业务诉求。",
    
    "在处理**{scenario}**遇到的由于**{topic}**触发的严重性能瓶颈或异常时，我们应当建立起标准、系统化的排查与根治链路：\n\n"
    "### 一、 问题诊断与指标监控（STAR 排查法）\n"
    "- **S（现象）**：在系统高负荷运行或业务高峰期，系统响应延迟陡增，甚至出现连接超时。\n"
    "- **T（分析）**：通过深度追踪（Tracing），定位到瓶颈聚焦在 {topic} 的底层执行开销（如上下文切换、锁竞争或内存争抢）。\n"
    "- **A（行动）**：使用性能剖析工具（Profiler）收集CPU火焰图，调整核心线程池、缓冲区和并发控制粒度。\n\n"
    "### 二、 核心机制解读与底层调优\n"
    "{base_desc}\n\n"
    "### 三、 生产环境根治方案\n"
    "1. **资源隔离与限流保护**：对 {topic} 分配独立的物理核心与内存池，避免互相抢占；\n"
    "2. **异步非阻塞重构**：采用事件驱动或协程机制重构核心链路；\n"
    "3. **熔断与柔性降级**：当延迟触发阈值（如 >100ms）时，立即启动降级策略，保证核心链路的稳定高可用。"
]

async def populate_db():
    print("Start generating high-quality interview questions for multiple majors...")
    
    questions_to_insert = []
    
    # 遍历所有专业、子类和主题，使用交叉模板乘法来生成海量不重复的高精题目
    # 目标生成 2040 题（大约 17 个子分类，每个子分类生成 120 题）
    
    all_subcategories = []
    for major, subs in MAJORS_DATA.items():
        for sub, topics in subs.items():
            all_subcategories.append((major, sub, topics))
            
    questions_per_sub = 120  # 17 * 120 = 2040 题
    
    for major, sub, topics in all_subcategories:
        print(f"  Generating: [{major}] -> [{sub}]...")
        generated_count = 0
        
        while generated_count < questions_per_sub:
            # 随机挑选一个主题
            topic_name, base_desc = random.choice(topics)
            # 随机挑选一个业务场景
            scenario = random.choice(SCENARIOS)
            # 随机挑选一个问题和答案模板
            q_tpl = random.choice(QUESTION_TEMPLATES)
            a_tpl = random.choice(ANSWER_TEMPLATES)
            
            # 生成具体的问题和答案
            q_text = q_tpl.format(scenario=scenario, topic=topic_name)
            a_text = a_tpl.format(scenario=scenario, topic=topic_name, base_desc=base_desc)
            
            # 设定随机难度与标签
            difficulty = random.choice([1, 2, 3, 4, 5])
            tags = [sub, topic_name, "Interview", f"Diff-{difficulty}"]
            
            # 去重：确保问题内容在本次批量生成中是唯一的
            if any(q.question_text == q_text for q in questions_to_insert):
                continue
                
            q_id = str(uuid.uuid4())
            simhash = str(hash(q_text))  # 简单模拟去重指纹
            
            q_obj = Question(
                id=q_id,
                category=major,
                sub_category=sub,
                difficulty=difficulty,
                question_text=q_text,
                answer_text=a_text,
                source="seed_expanded",
                tags=tags,
                simhash=simhash,
                use_count=0
            )
            
            questions_to_insert.append(q_obj)
            generated_count += 1

    print(f"Generation complete! Total generated: {len(questions_to_insert)}")
    
    # 写入数据库
    try:
        async with AsyncSessionLocal() as db:
            print("Clearing old questions in database...")
            await db.execute(delete(Question))
            
            print("Bulk inserting questions into database...")
            chunk_size = 200
            for i in range(0, len(questions_to_insert), chunk_size):
                chunk = questions_to_insert[i:i+chunk_size]
                db.add_all(chunk)
                await db.commit()
                print(f"  Successfully inserted {min(i + chunk_size, len(questions_to_insert))}/{len(questions_to_insert)}...")
                
            print("Successfully populated all questions into PostgreSQL database.")
            
    except Exception as e:
        print(f"Error seeding database: {e}")

if __name__ == "__main__":
    asyncio.run(populate_db())
