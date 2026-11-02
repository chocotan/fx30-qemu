#include "device-models/pin-registry-core.h"
#include "device-models/adf-device.h"
#include "device-models/hdmi-pin-device.h"
#include "device-models/hdmi-device.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
int fx30_pin_connect(unsigned int,void *,const struct full_imaging_io *,int *);
int fx30_pin_connect_release(unsigned int,void *,int (*)(unsigned int,void *),void (*)(const char *,const char *),int *);
static void *queued;
static unsigned int last_destination;
struct message{unsigned int size,source;unsigned char bytes[];};
static struct message *meta(void *p){return (struct message *)((unsigned char *)p-sizeof(struct message));}
static int allocate(unsigned int id,void **out,unsigned int n,unsigned int count){(void)id;assert(count==1);struct message *m=calloc(1,sizeof *m+n);assert(m);m->size=n;*out=m->bytes;return 0;}
static int release(unsigned int id,void *p){(void)id;free(meta(p));return 0;}
static void setsource(void *p,unsigned int id){meta(p)->source=id;}
static unsigned int source(void *p){return meta(p)->source;}
static unsigned int size(void *p){return meta(p)->size;}
static int send(unsigned int dst,void *p){assert(!queued);queued=p;last_destination=dst;return 0;}
static void log_event(const char *a,const char *b){(void)a;(void)b;}
static void put16(unsigned char *p,unsigned int x){p[0]=x;p[1]=x>>8;}
static void put32(unsigned char *p,unsigned int x){for(unsigned i=0;i<4;i++)p[i]=x>>(8*i);}
int main(void){
    const struct full_imaging_io io={allocate,release,setsource,send,size,source,log_event};
    full_adf_test_set_state(9,1);full_hdmi_pin_test_set_state(1,1);
    void *request;allocate(FULL_ADF_CP,&request,64,1);unsigned char *p=request;
    unsigned int caller=0x81cf61ca;
    put32(p,caller);put32(p+4,0xa0a0a0a0);put16(p+8,1);put16(p+10,64);
    put32(p+12,24);put32(p+16,64);put16(p+24,0x1000);put16(p+26,1);put16(p+28,40);put16(p+30,2);
    const unsigned int a[4]={5,2,0,FULL_ADF_CP},b[4]={5,1,0,FULL_HDMI_PIN_CP};
    memcpy(p+32,a,16);memcpy(p+48,b,16);setsource(p,caller);
    p[4]^=1;int result=999;
    assert(fx30_pin_connect(FULL_ADF_CP,request,&io,&result) && result==-1024 && !queued);
    p[4]^=1;
    assert(fx30_pin_connect(FULL_ADF_CP,request,&io,&result) && !result && queued && last_destination==caller);
    assert(size(queued)==56 && source(queued)==FULL_ADF_CP && ((unsigned char *)queued)[27]==0x80);
    struct full_vef_snapshot x,y;full_adf_snapshot(&x);full_hdmi_pin_snapshot(&y);
    assert(x.pins[9].state==0 && y.pins[1].state==0 && !x.pending && !y.pending);
    assert(!memcmp(x.pins[9].peer,b,16) && !memcmp(y.pins[1].peer,a,16));
    struct full_hdmi_snapshot hdmi;full_hdmi_snapshot(&hdmi);assert(hdmi.audio_pin_connected_known && hdmi.audio_pin_connected==1);
    assert(fx30_pin_connect_release(caller,queued,release,0,&result) && result==0);queued=0;
    puts("FX30_PIN_CONNECT_SELFTEST_PASS");
}
