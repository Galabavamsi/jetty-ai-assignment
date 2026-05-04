"""
Automatic topic tagging using keyword matching against a curated topic dictionary.
Extracts topics from title + content text.
"""

import re
from collections import Counter

TOPIC_DICT = {
    "AI & Machine Learning": [
        "artificial intelligence", "machine learning", "deep learning", "neural network",
        "natural language processing", "nlp", "computer vision", "reinforcement learning",
        "transformer", "gpt", "llm", "large language model", "generative ai", "genai",
        "chatgpt", "openai", "bert", "tokenization", "fine-tuning", "supervised learning",
        "unsupervised learning", "semi-supervised", "transfer learning", "model training",
        "feature engineering", "overfitting", "gradient descent", "backpropagation",
        "convolutional neural network", "cnn", "rnn", "lstm", "attention mechanism"
    ],
    "Data Science": [
        "data science", "data analysis", "data mining", "big data", "data visualization",
        "statistics", "predictive modeling", "data pipeline", "etl", "data engineering",
        "pandas", "numpy", "scikit-learn", "jupyter", "dataframe", "sql", "nosql",
        "data warehouse", "data lake", "business intelligence", "tableau", "power bi",
        "exploratory data analysis", "eda", "feature selection", "dimensionality reduction"
    ],
    "Healthcare & Medicine": [
        "healthcare", "medical", "medicine", "clinical", "diagnosis", "treatment",
        "patient", "hospital", "surgery", "disease", "cancer", "diabetes", "covid",
        "vaccine", "drug", "pharmaceutical", "fda", "nih", "pubmed", "radiology",
        "pathology", "genomics", "proteomics", "epidemiology", "public health",
        "mental health", "telemedicine", "ehr", "electronic health record", "medical imaging",
        "mri", "ct scan", "biomarker", "clinical trial", "therapy", "anomaly detection"
    ],
    "Technology": [
        "technology", "tech", "software", "hardware", "startup", "innovation",
        "digital transformation", "automation", "internet", "browser", "app",
        "application", "platform", "infrastructure", "devops", "agile", "sdlc",
        "open source", "github", "api", "microservices", "serverless", "docker",
        "kubernetes", "container", "saas", "paas", "iaas", "cloud-native"
    ],
    "Programming": [
        "programming", "coding", "developer", "engineer", "python", "javascript",
        "typescript", "java", "golang", "rust", "c++", "ruby", "php", "swift",
        "kotlin", "scala", "algorithm", "data structure", "design pattern",
        "code review", "debugging", "testing", "unit test", "integration test",
        "refactoring", "clean code", "solid", "oop", "functional programming",
        "web development", "frontend", "backend", "fullstack", "react", "angular",
        "vue", "node.js", "django", "flask", "spring boot", "express"
    ],
    "Cybersecurity": [
        "cybersecurity", "security", "encryption", "vulnerability", "malware",
        "phishing", "ransomware", "ddos", "firewall", "penetration testing",
        "ethical hacking", "zero-day", "authentication", "authorization", "oauth",
        "privacy", "gdpr", "data breach", "cyber attack", "threat detection",
        "incident response", "siem", "soc", "zero trust", "xss", "sql injection"
    ],
    "Cloud Computing": [
        "cloud", "aws", "azure", "gcp", "google cloud", "amazon web services",
        "cloud storage", "cloud security", "hybrid cloud", "multi-cloud",
        "edge computing", "load balancing", "auto scaling", "lambda", "ec2",
        "s3", "cloud formation", "terraform", "iac", "infrastructure as code"
    ],
    "Blockchain & Web3": [
        "blockchain", "cryptocurrency", "bitcoin", "ethereum", "smart contract",
        "defi", "decentralized", "nft", "web3", "dao", "consensus", "mining",
        "solidity", "metamask", "token", "distributed ledger", "dlt"
    ],
    "Robotics & IoT": [
        "robotics", "robot", "automation", "iot", "internet of things", "sensor",
        "actuator", "embedded systems", "raspberry pi", "arduino", "firmware",
        "autonomous", "drone", "self-driving", "autonomous vehicle", "lidar"
    ],
    "Science": [
        "science", "scientific", "research", "physics", "chemistry", "biology",
        "mathematics", "astronomy", "neuroscience", "genetics", "quantum",
        "experiment", "hypothesis", "peer review", "academic", "journal", "study"
    ],
    "Ethics & Policy": [
        "ethics", "ethical", "policy", "regulation", "compliance", "governance",
        "bias", "fairness", "transparency", "accountability", "responsible ai",
        "ai safety", "alignment", "regulation", "legislation", "eu ai act"
    ],
    "Business": [
        "business", "startup", "entrepreneur", "funding", "venture capital",
        "marketing", "strategy", "management", "leadership", "product management",
        "agile", "scrum", "kpi", "roi", "revenue", "saas", "b2b", "b2c",
        "digital marketing", "seo", "growth hacking", "sales"
    ],
    "Design": [
        "design", "ui", "ux", "user experience", "user interface", "figma",
        "sketch", "prototype", "wireframe", "usability", "accessibility",
        "responsive design", "graphic design", "visual design", "interaction design"
    ],
    "Mobile Development": [
        "mobile", "android", "ios", "iphone", "flutter", "react native",
        "xamarin", "mobile app", "play store", "app store", "swiftui", "jetpack"
    ],
    "Education": [
        "education", "learning", "teaching", "course", "tutorial", "online learning",
        "mooc", "coursera", "edx", "udemy", "bootcamp", "certification",
        "skill development", "training", "pedagogy", "e-learning"
    ],
    "Environment": [
        "environment", "climate", "sustainability", "renewable energy", "solar",
        "wind power", "carbon", "emissions", "green", "recycling", "conservation",
        "climate change", "global warming", "esg", "clean energy"
    ]
}

class TopicTagger:
    def __init__(self, topic_dict=None):
        self.topic_dict = topic_dict or TOPIC_DICT
        self._compile_patterns()

    def _compile_patterns(self):
        self._patterns = {}
        for topic, keywords in self.topic_dict.items():
            pattern_str = r'\b(?:' + '|'.join(re.escape(kw) for kw in keywords) + r')\b'
            self._patterns[topic] = re.compile(pattern_str, re.IGNORECASE)

    def extract_tags(self, text, title="", max_tags=5, min_score=1):
        if not text and not title:
            return []

        combined = f"{title} {title} {text}"
        topic_scores = Counter()

        for topic, pattern in self._patterns.items():
            matches = pattern.findall(combined)
            if matches:
                topic_scores[topic] = len(matches)

        sorted_topics = [topic for topic, score in topic_scores.most_common() if score >= min_score]
        return sorted_topics[:max_tags]

    def extract_tags_with_scores(self, text, title="", max_tags=5, min_score=1):
        if not text and not title:
            return []

        combined = f"{title} {title} {text}"
        topic_scores = Counter()

        for topic, pattern in self._patterns.items():
            matches = pattern.findall(combined)
            if matches:
                topic_scores[topic] = len(matches)

        sorted_topics = topic_scores.most_common(max_tags)
        return {t: s for t, s in sorted_topics if s >= min_score}
