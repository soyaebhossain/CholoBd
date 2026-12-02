"""Bangla for fixed English labels that live in Python (choices, section names).

Templates use ``{% tx label %}``: Bangla when the site is in Bangla and the
label is listed here, otherwise the English label unchanged.
"""

BANGLA_TERMS = {
    # Community sections
    "Community Home": "কমিউনিটি হোম",
    "Latest community posts with searchable travel filters across Bangladesh.": "বাংলাদেশ ভ্রমণ নিয়ে সর্বশেষ পোস্ট, খোঁজার ফিল্টারসহ।",
    "Travel Discussions": "ভ্রমণ আলোচনা",
    "Open-ended travel conversations and community discussions.": "ভ্রমণ নিয়ে খোলামেলা আলোচনা।",
    "Help & Questions": "সাহায্য ও প্রশ্ন",
    "Questions, help requests, and unresolved travel problems.": "প্রশ্ন, সাহায্যের অনুরোধ আর ভ্রমণের সমস্যা।",
    "Trip Planning": "ট্রিপ পরিকল্পনা",
    "Plan routes, dates, and travel checklists with the community.": "রুট, তারিখ আর চেকলিস্ট সবাই মিলে ঠিক করুন।",
    "Budget Travel": "কম খরচে ভ্রমণ",
    "Cheap routes, low-cost stays, and money-saving travel tips.": "সস্তা রুট, কম খরচে থাকা আর টাকা বাঁচানোর টিপস।",
    "Hotels & Stay": "হোটেল ও থাকা",
    "Hotel, resort, hostel, and guest house recommendations.": "হোটেল, রিসোর্ট, হোস্টেল আর গেস্ট হাউসের পরামর্শ।",
    "Transport Advice": "যাতায়াত পরামর্শ",
    "Bus, launch, train, route, fare, and safety guidance.": "বাস, লঞ্চ, ট্রেন, ভাড়া আর নিরাপত্তার তথ্য।",
    "Travel Guides": "ভ্রমণ গাইড",
    "Guides, tutorials, and practical travel information.": "গাইড আর কাজের ভ্রমণ তথ্য।",
    "Popular Posts": "জনপ্রিয় পোস্ট",
    "Posts ranked by likes, comments, and community views.": "লাইক, কমেন্ট আর ভিউ অনুযায়ী সাজানো পোস্ট।",
    "My Posts": "আমার পোস্ট",
    "All community posts created from your account.": "আপনার অ্যাকাউন্ট থেকে করা সব পোস্ট।",
    "Saved Posts": "সেভ করা পোস্ট",
    "Posts you bookmarked for later reference.": "পরে পড়ার জন্য সেভ করা পোস্ট।",
    "Media Gallery": "মিডিয়া গ্যালারি",
    "Community posts that include images, videos, or audio attachments.": "ছবি, ভিডিও বা অডিওসহ পোস্ট।",
    "Community Members": "কমিউনিটির সদস্য",
    "Travelers participating in the Cholo Bd community.": "Cholo Bd কমিউনিটির ভ্রমণকারীরা।",
    "Travel Buddies": "ভ্রমণসঙ্গী",
    "Find people going to the same place on the same dates.": "একই সময়ে একই জায়গায় যাচ্ছেন এমন মানুষ খুঁজুন।",
    # Post types
    "Discussion": "আলোচনা",
    "Travel Guide": "ভ্রমণ গাইড",
    "Travel Buddy": "ভ্রমণসঙ্গী",
    "Travel Question": "ভ্রমণ প্রশ্ন",
    "Travel Experience": "ভ্রমণ অভিজ্ঞতা",
    "Budget Help": "বাজেট সাহায্য",
    "Hotel Recommendation": "হোটেল পরামর্শ",
    "Trip Plan": "ট্রিপ প্ল্যান",
    "Travel Warning": "ভ্রমণ সতর্কতা",
    "Lost & Found": "হারানো ও প্রাপ্তি",
    # Sort / filter options
    "Latest first": "নতুন আগে",
    "Oldest first": "পুরনো আগে",
    "Most popular": "সবচেয়ে জনপ্রিয়",
    "Most discussed": "সবচেয়ে বেশি আলোচিত",
    "Most viewed": "সবচেয়ে বেশি দেখা",
    "Most liked": "সবচেয়ে বেশি লাইক",
    "All status": "সব অবস্থা",
    "Resolved": "সমাধান হয়েছে",
    "Unresolved": "সমাধান হয়নি",
    "All media": "সব মিডিয়া",
    "Image": "ছবি",
    "Video": "ভিডিও",
    "Audio": "অডিও",
    # Reactions
    "Like": "লাইক",
    "Love": "ভালোবাসা",
    "Care": "পাশে আছি",
    "Wow": "অসাধারণ",
    "Helpful": "কাজের",
    # Notification kinds
    "Post Reply": "পোস্টে উত্তর",
    "Comment": "কমেন্ট",
    "Mention": "মেনশন",
    "Answer": "উত্তর",
    "Follow": "ফলো",
    "Direct Message": "মেসেজ",
    "Call": "কল",
    "Answer accepted": "উত্তর গৃহীত",
    "New reply": "নতুন উত্তর",
    # Report reasons
    "Spam or advertising": "স্প্যাম বা বিজ্ঞাপন",
    "Scam or fraud": "প্রতারণা",
    "Harassment or hate": "হয়রানি বা ঘৃণা",
    "Wrong or dangerous info": "ভুল বা বিপজ্জনক তথ্য",
    "Something else": "অন্য কিছু",
    # Verified badges
    "Local guide": "স্থানীয় গাইড",
    "Verified agency": "ভেরিফায়েড এজেন্সি",
    "Travel expert": "ভ্রমণ বিশেষজ্ঞ",
}


def bangla_term(text):
    return BANGLA_TERMS.get(str(text), "")
