/* SPDX-License-Identifier: MIT */
#define _GNU_SOURCE
#include "device-models/pin-registry-core.h"
#include "device-models/adf-device.h"
#include "device-models/hdmi-pin-device.h"
#include "device-models/hdmi-device.h"
#include <pthread.h>
#include <string.h>
#include <stdio.h>

struct pin_registry_owner *full_hdmi_pin_registry(void);
static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static void *live_reply;
static unsigned int reply_owner;
static int faulted;
static const unsigned int source_pin[4]={5,2,0,FULL_ADF_CP};
static const unsigned int peer_pin[4]={5,1,0,FULL_HDMI_PIN_CP};
static unsigned int le16(const unsigned char *p){return p[0]|(unsigned int)p[1]<<8;}
static unsigned int le32(const unsigned char *p){return le16(p)|le16(p+2)<<16;}
static void put16(unsigned char *p,unsigned int v){p[0]=v;p[1]=v>>8;}
static void put32(unsigned char *p,unsigned int v){for(unsigned int i=0;i<4;i++)p[i]=v>>(8*i);}
static int link_matches(struct pin_registry_owner *owner,const unsigned int *self,const unsigned int *peer){
    struct full_vef_snapshot state;pin_registry_snapshot(owner,&state);
    if(state.faults || state.pending)return 0;
    for(unsigned int i=0;i<owner->count;i++)
        if(!memcmp(state.pins[i].self,self,16))return state.pins[i].state==0 && !memcmp(state.pins[i].peer,peer,16);
    return 0;
}

int fx30_pin_connect(unsigned int destination,void *request,const struct full_imaging_io *io,int *result){
    if(destination!=FULL_ADF_CP || !request || !io || !io->size || io->size(request)!=64)return 0;
    const unsigned char *in=request;
    if(le16(in+24)!=0x1000 || le16(in+26)!=1)return 0;
    if(!io->source || !io->allocate || !io->release || !io->set_source || !io->send){*result=-1021;return 1;}
    unsigned int caller=io->source(request);
    if((caller>>28)!=8 || caller!=le32(in) || le32(in+4)!=0xa0a0a0a0u || le16(in+8)!=1 ||
       le16(in+10)!=64 || le32(in+12)!=24 || le32(in+16)!=64 || le16(in+28)!=40 || le16(in+30)!=2 ||
       memcmp(in+32,source_pin,16) || memcmp(in+48,peer_pin,16)){*result=-1024;return 1;}
    pthread_mutex_lock(&lock);
    if(faulted || live_reply){pthread_mutex_unlock(&lock);*result=-1021;return 1;}
    struct pin_registry_owner *a=full_adf_registry(),*b=full_hdmi_pin_registry();
    void *reply=0;int rc=io->allocate(caller,&reply,56,1);
    if(rc || !reply || reply==request){pthread_mutex_unlock(&lock);*result=rc?rc:-1021;return 1;}
    /* Explicit functional graph model: both registered endpoints consume their
     * peer keys through the common four-stage connection state machine. */
    for(unsigned int step=1;step<=4;step++)
        if(pin_registry_connect_step(a,b,source_pin,peer_pin,step)){
            faulted=1;io->release(caller,reply);pthread_mutex_unlock(&lock);*result=-1021;return 1;
        }
    if(full_hdmi_audio_pin_connected_one() || !link_matches(a,source_pin,peer_pin) || !link_matches(b,peer_pin,source_pin)){
        faulted=1;io->release(caller,reply);pthread_mutex_unlock(&lock);*result=-1021;return 1;
    }
    unsigned char *out=reply;memset(out,0,56);
    put32(out+4,0xa0a0a0a0u);put16(out+8,1);put16(out+10,56);put32(out+12,24);put32(out+16,56);
    put16(out+24,0x1000);put16(out+26,0x8001);put16(out+28,32);put16(out+30,2);
    memcpy(out+32,source_pin,16);io->set_source(reply,destination);
    live_reply=reply;reply_owner=caller;rc=io->send(caller,reply);
    if(rc){live_reply=0;faulted=1;io->release(caller,reply);pthread_mutex_unlock(&lock);*result=rc;return 1;}
    rc=io->release(destination,request);
    if(rc)faulted=1;
    char text[240];snprintf(text,sizeof text,"virtual ADF audio OUT0 -> HDMI audio IN0; bidirectional peer state=0 verified; hdmi_audio_connected=1 request_free=%d pixels=0 physical_compatibility=unverified",rc);
    if(io->record)io->record("FX30_PIN_CONNECT ",text);
    pthread_mutex_unlock(&lock);*result=rc;return 1;
}
int fx30_pin_connect_release(unsigned int destination,void *message,int (*release)(unsigned int,void *),void (*record)(const char *,const char *),int *result){
    pthread_mutex_lock(&lock);
    if(!message || message!=live_reply){pthread_mutex_unlock(&lock);return 0;}
    unsigned int expected=reply_owner;
    *result=destination==expected?release(destination,message):-1021;
    if(*result)faulted=1;else live_reply=0;
    pthread_mutex_unlock(&lock);
    char text[120];snprintf(text,sizeof text,"destination=%#x expected=%#x rc=%d ap_reply_freed=%u",destination,expected,*result,(unsigned int)(!*result));
    if(record)record("FX30_PIN_CONNECT_REPLY_FREE ",text);
    return 1;
}
