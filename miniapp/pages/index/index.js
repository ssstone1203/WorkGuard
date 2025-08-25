// index.js
Page({
  data: {},
  
  onLoad() {
    console.log('页面加载，正在通过web-view加载外部网站');
  },
  
  onShareAppMessage(options) {
    // 当web-view内的网页需要分享时，返回自定义分享内容
    return {
      title: 'Fatigue Free',
      path: '/pages/index/index',
      imageUrl: '/images/share.png' // 如果有分享图片可以设置
    }
  }
})
